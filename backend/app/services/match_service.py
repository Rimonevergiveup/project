"""
Match Service
=============
Orchestrates the matching logic for persons and documents using async background tasks,
deduplication lock, configurable limits, timeouts, and structured logging.
"""

import asyncio
import logging
import threading
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from supabase import Client as SupabaseClient

from app.ai.matching_engine import MatchingEngine, MatchResult, PersonData, matching_engine as _default_engine
from app.core.exceptions import RecordNotFoundException
from app.core.logger import get_logger
from app.core.job_manager import job_manager
from app.core.events import event_bus
from app.config import get_settings

from app.repositories.found_repository import FoundRepository
from app.repositories.lost_repository import LostRepository
from app.repositories.document_repository import DocumentRepository
from app.repositories.match_repository import MatchRepository

logger = get_logger(__name__)

# Serialises model inference across concurrent match tasks. Previously the
# (CPU-bound) engine ran directly on the event loop, which both blocked the
# server and implicitly serialised inference; running it in a worker thread
# keeps the loop responsive, and this lock preserves the serial execution.
_engine_lock = threading.Lock()

# Service-layer exceptions
class MatchServiceError(Exception): pass
class PersonNotFoundError(MatchServiceError): pass
class DocumentNotFoundError(MatchServiceError): pass
class DatabaseLoadError(MatchServiceError): pass
class MatchingError(MatchServiceError): pass

def _row_to_person_data(row: Dict[str, Any]) -> PersonData:
    normalised = dict(row)
    if "name" in normalised and "full_name" not in normalised:
        normalised["full_name"] = normalised.pop("name")

    # The posts table stores location combined as "Division, District" while
    # the matching engine scores separate division/district fields. Without
    # this split the 15% location component was always 0.
    if not normalised.get("division") and not normalised.get("district"):
        location = (normalised.get("location") or "").strip()
        if "," in location:
            division, _, district = location.partition(",")
            normalised["division"] = division.strip() or None
            normalised["district"] = district.strip() or None
        elif location:
            normalised["division"] = location

    return PersonData.from_dict(normalised)

class MatchService:
    def __init__(self, db: SupabaseClient, engine: Optional[MatchingEngine] = None):
        self._db = db
        self._engine: MatchingEngine = engine or _default_engine
        self.settings = get_settings()
        
        # Simple dependency injection wrapper
        class _Wrapper:
            def __init__(self, client):
                self.client = client
            def get_client(self):
                return self.client
                
        self.lost_repo = LostRepository(_Wrapper(self._db))
        self.found_repo = FoundRepository(_Wrapper(self._db))
        self.doc_repo = DocumentRepository(_Wrapper(self._db))
        self.match_repo = MatchRepository(_Wrapper(self._db))

    async def find_matches_for_person(self, report_id: str, is_lost: bool) -> None:
        """
        Runs the async matching process for a Person report.
        """
        task_id = f"person_match_{report_id}"
        if not job_manager.try_acquire(task_id):
            return
            
        try:
            await asyncio.wait_for(
                self._run_person_match(report_id, is_lost),
                timeout=self.settings.MATCHING_TASK_TIMEOUT
            )
        except asyncio.TimeoutError:
            logger.error("Match task timed out | task_id=%s | timeout=%ss", task_id, self.settings.MATCHING_TASK_TIMEOUT)
        except Exception as e:
            logger.exception("Error during person matching | task_id=%s | error=%s", task_id, e)
        finally:
            job_manager.release(task_id)

    async def _run_person_match(self, report_id: str, is_lost: bool) -> None:
        start_time = time.time()
        
        source_repo = self.lost_repo if is_lost else self.found_repo
        target_repo = self.found_repo if is_lost else self.lost_repo
        
        # 1. Load source
        source_row = await source_repo.get_by_id(report_id)
        if not source_row:
            raise PersonNotFoundError(f"Source person report not found: {report_id}")
            
        source_person = _row_to_person_data(source_row)

        # 2. Pre-filter candidates.
        # Location is stored combined ("Division, District"); filtering with
        # the full string required a near-exact match and silently excluded
        # almost every candidate. Filter by the division part only — the
        # engine still scores full location precision (15% weight).
        location = source_row.get("location") or ""
        location_filter = location.split(",")[0].strip() or None

        candidates_raw = await target_repo.get_matching_candidates(
            location=location_filter,
            limit=self.settings.MATCHING_MAX_CANDIDATES
        )
        
        candidates = [
            _row_to_person_data(c) for c in candidates_raw
            if c.get("face_embedding") is not None
        ]
        
        candidate_count = len(candidates)
        if candidate_count == 0:
            logger.info("No candidates found for person matching | report_id=%s", report_id)
            return

        # 3. Match
        # NOTE: MatchingEngine returns scores on a 0–100 scale, while
        # PERSON_MATCH_THRESHOLD (and everything stored in the DB / shown by
        # Flutter) uses a 0–1 scale. Convert at this boundary.
        # The engine is CPU-bound (sentence embeddings); run it in a worker
        # thread so it doesn't block the event loop, and serialise inference
        # with _engine_lock (same effective ordering as before).
        def _run_engine() -> List[MatchResult]:
            with _engine_lock:
                return self._engine.find_top_matches(
                    found_person=source_person,
                    lost_persons=candidates,
                    top_n=self.settings.MATCHING_BATCH_SIZE,
                    min_score=self.settings.PERSON_MATCH_THRESHOLD * 100.0
                )

        results = await asyncio.to_thread(_run_engine)
        
        exec_time = time.time() - start_time
        logger.info(
            "Person Match execution | candidate_count=%d | threshold=%.2f | exec_time=%.2fs",
            candidate_count, self.settings.PERSON_MATCH_THRESHOLD, exec_time
        )
        
        # 4. Upsert and emit
        for res in results:
            lost_id = report_id if is_lost else res.lost_person_id
            found_id = res.lost_person_id if is_lost else report_id

            # Engine scores are 0–100; the DB/Flutter contract is 0–1.
            score = res.final_score / 100.0

            confidence = "Low"
            if score > 0.8: confidence = "High"
            elif score > 0.6: confidence = "Medium"

            matched_fields = {
                "face": round(res.face_similarity / 100.0, 2),
                "description": round(res.description_similarity / 100.0, 2),
                "location": round(res.location_similarity / 100.0, 2),
                "age": round(res.age_similarity / 100.0, 2),
                "gender": round(res.gender_similarity / 100.0, 2),
            }

            now_dt = datetime.now(timezone.utc).isoformat()

            payload = {
                "lost_post_id": lost_id,
                "found_post_id": found_id,
                "similarity_score": round(score, 2),
                "final_score": round(score, 2),
                "confidence_level": confidence,
                "matched_fields": matched_fields,
                "status": "pending",
                "updated_at": now_dt
            }

            match_record = await self.match_repo.create_person_match(payload)

            event_bus.emit("match_created", {
                "match_id": match_record.get("id"),
                "match_type": "person",
                "lost_post_id": lost_id,
                "found_post_id": found_id,
                "similarity_score": round(score, 2),
                "confidence_level": confidence,
                "matched_fields": matched_fields
            })

    async def find_matches_for_document(self, doc_id: str, is_lost: bool) -> None:
        """
        Runs the async matching process for a Document report.
        """
        task_id = f"doc_match_{doc_id}"
        if not job_manager.try_acquire(task_id):
            return
            
        try:
            await asyncio.wait_for(
                self._run_document_match(doc_id, is_lost),
                timeout=self.settings.MATCHING_TASK_TIMEOUT
            )
        except asyncio.TimeoutError:
            logger.error("Document match task timed out | task_id=%s", task_id)
        except Exception as e:
            logger.exception("Error during document matching | task_id=%s | error=%s", task_id, e)
        finally:
            job_manager.release(task_id)

    async def _run_document_match(self, doc_id: str, is_lost: bool) -> None:
        start_time = time.time()
        
        # 1. Load source
        source_doc = await self.doc_repo.get_by_id(doc_id)
        if not source_doc:
            raise DocumentNotFoundError(f"Source document not found: {doc_id}")
            
        target_type = "found" if is_lost else "lost"
        doc_type = source_doc.get("doc_type")
        location = source_doc.get("location")
        source_keywords = source_doc.get("nlp_keywords") or []
        source_owner = (source_doc.get("owner_name") or "").lower()
        
        # 2. Pre-filter candidates
        candidates = await self.doc_repo.get_matching_candidates(
            doc_type=doc_type,
            type_filter=target_type,
            location=location,
            limit=self.settings.MATCHING_MAX_CANDIDATES
        )
        
        candidate_count = len(candidates)
        if candidate_count == 0:
            logger.info("No candidates found for document matching | doc_id=%s", doc_id)
            return
            
        # 3. Match
        query_set = {k.lower() for k in source_keywords if k}
        
        matches_found = 0
        for cand in candidates:
            if matches_found >= self.settings.MATCHING_BATCH_SIZE:
                break
                
            cand_id = cand["id"]
            cand_keywords = cand.get("nlp_keywords") or []
            cand_set = {k.lower() for k in cand_keywords if k}
            
            similarity = 0.0
            matched_fields = {}
            
            if query_set and cand_set:
                intersection = len(query_set & cand_set)
                union = len(query_set | cand_set)
                similarity = intersection / union if union > 0 else 0.0
                matched_fields["keywords_jaccard"] = round(similarity, 2)
            
            cand_owner = (cand.get("owner_name") or "").lower()
            if source_owner and cand_owner and source_owner == cand_owner:
                similarity += 0.3 # Bonus for exact name match
                matched_fields["owner_name"] = 1.0
                
            similarity = min(similarity, 1.0)
            
            if similarity >= self.settings.DOCUMENT_MATCH_THRESHOLD:
                matches_found += 1
                lost_id = doc_id if is_lost else cand_id
                found_id = cand_id if is_lost else doc_id

                # document_matches columns are doc_id_1/doc_id_2/user_id_1/
                # user_id_2/match_score/nlp_similarity/status (FINAL_SETUP.sql).
                # Convention: *_1 = lost side, *_2 = found side.
                source_author = source_doc.get("authorId")
                cand_author = cand.get("authorId")
                lost_user = source_author if is_lost else cand_author
                found_user = cand_author if is_lost else source_author

                confidence = "Low"
                if similarity > 0.8: confidence = "High"
                elif similarity > 0.5: confidence = "Medium"

                payload = {
                    "doc_id_1": lost_id,
                    "doc_id_2": found_id,
                    "user_id_1": lost_user,
                    "user_id_2": found_user,
                    "match_score": round(similarity, 2),
                    "nlp_similarity": matched_fields.get("keywords_jaccard", 0.0),
                    "status": "pending",
                }

                match_record = await self.match_repo.create_document_match(payload)
                
                event_bus.emit("match_created", {
                    "match_id": match_record.get("id"),
                    "match_type": "document",
                    "lost_post_id": lost_id,
                    "found_post_id": found_id,
                    "similarity_score": round(similarity, 2),
                    "confidence_level": confidence
                })
                
        exec_time = time.time() - start_time
        logger.info(
            "Document Match execution | candidate_count=%d | threshold=%.2f | exec_time=%.2fs",
            candidate_count, self.settings.DOCUMENT_MATCH_THRESHOLD, exec_time
        )

    async def get_full_match_details(self, match_id: str, user_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieves a valid match and joins it with the corresponding posts and users.
        Enforces strong authorization (user must be the author of one of the posts).
        """
        match_record = await self.match_repo.get_person_match(match_id)
        match_type = "person"
        
        if not match_record:
            match_record = await self.match_repo.get_document_match(match_id)
            match_type = "document"
            
        if not match_record:
            return None
            
        status = match_record.get("status")
        if status in ["deleted", "expired"]:
            return None

        match_record["match_type"] = match_type
        
        # 1. Fetch posts
        if match_type == "person":
            lost_post_id = match_record.get("lost_post_id")
            found_post_id = match_record.get("found_post_id")
            lost_post = await self.lost_repo.get_by_id(lost_post_id)
            found_post = await self.found_repo.get_by_id(found_post_id)
        else:
            # document_matches uses doc_id_1 (lost) / doc_id_2 (found);
            # older field names kept as fallback for any legacy rows.
            lost_post_id = match_record.get("doc_id_1") or match_record.get("lost_document_id")
            found_post_id = match_record.get("doc_id_2") or match_record.get("found_document_id")
            if not lost_post_id or not found_post_id:
                return None
            try:
                lost_post = await self.doc_repo.get_by_id(lost_post_id)
                found_post = await self.doc_repo.get_by_id(found_post_id)
            except RecordNotFoundException:
                # DocumentRepository.get_by_id raises (unlike the person repos,
                # which return None). A deleted underlying document means the
                # match is no longer viewable — treat as not found (404), not 500.
                return None
            
        if not lost_post or not found_post:
            return None

        # Strip the internal AI vector from the response payload (512 floats,
        # never consumed by the client).
        for _post in (lost_post, found_post):
            if isinstance(_post, dict):
                _post.pop("face_embedding", None)

        # 2. Strong Authorization Check
        lost_author_id = lost_post.get("authorId")
        found_author_id = found_post.get("authorId")
        
        if user_id not in [lost_author_id, found_author_id]:
            from fastapi import HTTPException, status as http_status
            raise HTTPException(
                status_code=http_status.HTTP_403_FORBIDDEN,
                detail="You are not authorized to view this match."
            )

        # 3. Fetch users
        # Users are stored in the 'users' table (managed by Flutter auth controller)
        try:
            lost_user_res = self._db.table("users").select("id, uid, fullName, email, phoneNumber, district").eq("uid", lost_author_id).execute()
            found_user_res = self._db.table("users").select("id, uid, fullName, email, phoneNumber, district").eq("uid", found_author_id).execute()
            
            lost_user_raw = lost_user_res.data[0] if lost_user_res.data else {}
            found_user_raw = found_user_res.data[0] if found_user_res.data else {}
        except Exception as e:
            logger.error(f"Error fetching users for match {match_id}: {e}")
            lost_user_raw = {}
            found_user_raw = {}

        def safe_user(u):
            if not u: return {}
            # Map fields for the frontend
            return {
                "id": u.get("id"),
                "full_name": u.get("fullName", "Unknown User"),
                "profile_image": u.get("profile_image", None), # Future-proofing
                "email": u.get("email"),
                "phone": u.get("phoneNumber"),
                "district": u.get("district")
            }

        # 4. Compute `can_chat`
        can_chat = status in ["matched", "confirmed"]

        # 5. Check for existing conversation (preparation for Chat System)
        conversation_id = None
        if can_chat:
            try:
                # Assuming conversation might be linked to match_id or the two users.
                # We'll check by match_id as it's the most direct link for a Connect screen.
                conv_res = self._db.table("conversations").select("id").eq("match_id", match_id).execute()
                if conv_res.data:
                    conversation_id = conv_res.data[0].get("id")
            except Exception as e:
                logger.debug(f"Conversations table query skipped (might not exist yet): {e}")

        # 6. Build Final Response
        return {
            "match_id": match_id,
            "match_type": match_type,
            "status": status,
            "confidence_level": match_record.get("confidence_level"),
            # person_matches stores similarity_score; document_matches stores match_score
            "similarity_score": match_record.get("similarity_score", match_record.get("match_score")),
            "matched_fields": match_record.get("matched_fields", {}),
            "can_chat": can_chat,
            "conversation_id": conversation_id,
            "lost_post": lost_post,
            "found_post": found_post,
            "lost_user": safe_user(lost_user_raw),
            "found_user": safe_user(found_user_raw)
        }

    async def confirm_match(self, match_id: str, user_id: str, status: str, notification_service: Any) -> Dict[str, Any]:
        """
        Confirms or rejects a match, then triggers the appropriate notification.
        """
        if status not in ["confirmed", "rejected"]:
            raise ValueError(f"Invalid match status: {status}")
            
        match_record = await self.get_full_match_details(match_id, user_id)
        if not match_record:
            raise RecordNotFoundException(f"Match {match_id} not found or no longer valid.")
            
        current_status = match_record.get("status")
        if current_status == status:
            raise MatchServiceError(f"Match is already {status}.")
            
        match_type = match_record.get("match_type", "person")
        
        if status == "confirmed":
            updated_match = await self.match_repo.confirm_match(match_id, match_type=match_type)
        else:
            updated_match = await self.match_repo.reject_match(match_id, match_type=match_type)
            
        # Notification logic after action
        # Here we just emit or trigger directly. But match_service typically shouldn't depend on NotificationService directly in the method.
        # However, the user explicitly wanted us to pass it.
        try:
            message = "Your match was confirmed!" if status == "confirmed" else "A match was rejected."
            # Depending on if the acting user is the lost or found owner, we notify the OTHER party.
            # But here we just notify both or trigger an event. Let's trigger an event.
            event_bus.emit("match_status_updated", {
                "match_id": match_id,
                "match_type": match_type,
                "status": status,
                "acted_by_user_id": user_id
            })
        except Exception as e:
            logger.error("Failed to emit match_status_updated: %s", e)
            
        return updated_match
