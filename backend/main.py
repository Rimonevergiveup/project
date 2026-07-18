"""
Find People - FastAPI Backend with Supabase Integration
Production-ready API for AI-powered missing person & document search
"""
import os
import sys
import cv2
import numpy as np
import requests
import uvicorn
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, BackgroundTasks, File, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional, Dict
from dotenv import load_dotenv
from datetime import datetime

# Load environment variables
load_dotenv()

# Import Supabase configuration
from supabase_config import (
    initialize_supabase, 
    store_face_embedding, 
    search_similar_faces,
    store_document_data,
    search_similar_documents,
    create_notification,
    get_supabase_client
)

# Import AI Processor
from ai_processor import ai_processor

# ============================================================
# App Lifespan (replaces deprecated @app.on_event)
# ============================================================

supabase_initialized = False

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown logic"""
    global supabase_initialized
    supabase_initialized = initialize_supabase()
    if supabase_initialized:
        print("[SUCCESS] Supabase initialized successfully")
    else:
        print("[WARNING] Supabase initialization failed - some features may not work")
    yield
    # Shutdown cleanup
    print("[INFO] Server shutting down...")

# Initialize FastAPI App
app = FastAPI(
    title="Find People AI Backend",
    description="AI-powered backend for missing person & document identification using DeepFace, OpenCV, BNLP, and EasyOCR",
    version="3.0.0",
    lifespan=lifespan
)

# NOTE: AuthMiddleware / RequestLoggingMiddleware / ErrorHandlerMiddleware
# belong to the structured backend (app/main.py) and were never imported
# here — registering them crashed this legacy entrypoint at import time
# with a NameError. This legacy server is not the deployed app
# (Dockerfile runs `python run.py` → app.main:app); it is kept only for
# reference and must remain importable.

# Enable CORS for Flutter app
# Added LAST so it's the OUTERMOST middleware (executes first).
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
# ============================================================
# Pydantic Models
# ============================================================

class PostRequest(BaseModel):
    postId: str
    imageUrl: str
    description: str
    type: str
    name: str
    age: Optional[str] = None
    gender: Optional[str] = None
    location: Optional[str] = None
    phone: Optional[str] = None
    authorId: str

class DocumentRequest(BaseModel):
    docId: str
    imageUrl: str
    description: str
    type: str  # 'lost' or 'found'
    doc_type: str  # 'nid', 'passport', etc.
    owner_name: Optional[str] = None
    doc_number: Optional[str] = None
    location: Optional[str] = None
    phone: Optional[str] = None
    authorId: str

class SearchRequest(BaseModel):
    imageUrl: str
    threshold: Optional[float] = 0.5
    limit: Optional[int] = 5

class DocumentSearchRequest(BaseModel):
    description: str
    doc_type: Optional[str] = None
    owner_name: Optional[str] = None
    doc_number: Optional[str] = None
    limit: Optional[int] = 10

class FaceSearchResponse(BaseModel):
    matches: List[Dict]
    query_processed: bool
    message: str

class PostProcessResponse(BaseModel):
    status: str
    postId: str
    face_detected: bool
    keywords_extracted: int
    message: str

class HealthResponse(BaseModel):
    status: str
    service: str
    supabase_connected: bool
    timestamp: str

# ============================================================
# Health Check
# ============================================================

@app.get("/", response_model=HealthResponse)
def health_check():
    return HealthResponse(
        status="online",
        service="Find People AI Backend v3.0",
        supabase_connected=supabase_initialized,
        timestamp=datetime.now().isoformat()
    )

# ============================================================
# Person Post Endpoints
# ============================================================

@app.post("/analyze-post", response_model=PostProcessResponse)
async def analyze_post(post: PostRequest, background_tasks: BackgroundTasks):
    """Analyze a person post and extract AI features (face embedding + NLP)"""
    if not supabase_initialized:
        raise HTTPException(status_code=503, detail="Supabase not initialized")
    
    background_tasks.add_task(process_post_background, post)
    
    return PostProcessResponse(
        status="processing_started",
        postId=post.postId,
        face_detected=False,
        keywords_extracted=0,
        message="Post is being processed in background"
    )

def process_post_background(post: PostRequest):
    """Background task to process post with AI and find matches"""
    print("=" * 60, flush=True)
    print(f"[START] Processing post: {post.postId}", flush=True)
    print(f"[IMAGE] URL: {post.imageUrl[:80]}...", flush=True)
    print(f"[USER] Type: {post.type} | Name: {post.name}", flush=True)
    print("=" * 60, flush=True)
    
    try:
        # Step 1: AI Processing
        print(f"\n[STEP 1] Downloading and processing image...", flush=True)
        result = ai_processor.process_post(post.imageUrl, post.description)
        
        print(f"[INFO] Success: {result.get('success')}", flush=True)
        print(f"[INFO] Face embedding: {result.get('face_embedding') is not None}", flush=True)
        print(f"[INFO] Keywords: {len(result.get('nlp_keywords', []))}", flush=True)
        
        if not result['success']:
            print(f"\n[FAILED] AI processing failed: {result.get('error')}", flush=True)
            return
        
        if not result.get('face_embedding'):
            print(f"\n[WARNING] No face detected for post {post.postId}", flush=True)
        
        # Step 2: Store results
        user_data = {
            'type': post.type,
            'name': post.name,
            'age': post.age,
            'gender': post.gender,
            'location': post.location,
            'phone': post.phone,
            'authorId': post.authorId,
            'description': post.description,
            'entities': result['entities']
        }
        
        print(f"\n[STEP 2] Storing to Supabase...", flush=True)
        store_face_embedding(
            post_id=post.postId,
            face_embedding=result['face_embedding'] or [],
            nlp_keywords=result['nlp_keywords'],
            user_data=user_data,
            image_url=post.imageUrl
        )
        print(f"[SUCCESS] Data stored!", flush=True)
        
        # Step 3: Find matches
        if result.get('face_embedding'):
            print(f"\n[STEP 3] Searching for matches...", flush=True)
            try:
                find_and_notify_person_matches(
                    post_id=post.postId,
                    post_type=post.type,
                    author_id=post.authorId,
                    face_embedding=result['face_embedding'],
                    nlp_keywords=result['nlp_keywords'],
                    location=post.location,
                    name=post.name
                )
            except Exception as match_error:
                print(f"[WARNING] Match search failed: {match_error}", flush=True)
        
        print(f"\n{'=' * 60}", flush=True)
        print(f"[COMPLETE] Post processing done: {post.postId}", flush=True)
        print(f"{'=' * 60}\n", flush=True)
        
    except Exception as e:
        print(f"\n[ERROR] CRITICAL ERROR for post {post.postId}: {e}", flush=True)
        import traceback
        traceback.print_exc(file=sys.stdout)

def find_and_notify_person_matches(post_id: str, post_type: str, author_id: str,
                                    face_embedding: list, nlp_keywords: list,
                                    location: str, name: str):
    """Find matching posts and notify both users"""
    try:
        sb = get_supabase_client()
        if not sb:
            return
        
        opposite_type = 'found' if post_type == 'lost' else 'lost'
        print(f"[SEARCH] Looking for {opposite_type} posts matching '{name}'...")
        
        # Face similarity search via pgvector
        face_matches = search_similar_faces(
            query_embedding=face_embedding,
            threshold=0.4,
            limit=10
        )
        
        # Filter by opposite type and calculate combined score
        potential_matches = []
        for match in face_matches:
            match_data = match.get('data', {})
            if match_data.get('type') != opposite_type:
                continue
            
            # NLP similarity
            nlp_score = calculate_nlp_similarity(nlp_keywords, match_data.get('description', ''))
            
            # Combined score: 70% face + 30% NLP
            combined_score = (match['similarity'] * 0.7) + (nlp_score * 0.3)
            
            # Location bonus
            location_bonus = 0.1 if (location and match_data.get('location') and 
                                     location.lower() in match_data.get('location', '').lower()) else 0
            
            final_score = min(combined_score + location_bonus, 1.0)
            
            if final_score >= 0.4:
                potential_matches.append({
                    'match_id': match['id'],
                    'match_data': match_data,
                    'face_similarity': match['similarity'],
                    'nlp_score': nlp_score,
                    'combined_score': final_score
                })
        
        potential_matches.sort(key=lambda x: x['combined_score'], reverse=True)
        print(f"[SUCCESS] Found {len(potential_matches)} potential matches")
        
        # Notify for top 3 matches
        for match in potential_matches[:3]:
            create_person_match_notification(
                post_id=post_id,
                post_type=post_type,
                author_id=author_id,
                match_id=match['match_id'],
                match_data=match['match_data'],
                match_score=match['combined_score'],
                face_similarity=match['face_similarity'],
                nlp_similarity=match['nlp_score']
            )
        
    except Exception as e:
        print(f"[ERROR] Error finding matches: {e}")

def calculate_nlp_similarity(keywords1: list, description2: str) -> float:
    """Calculate similarity between keywords and description"""
    if not keywords1 or not description2:
        return 0.0
    
    try:
        keywords2 = ai_processor.extract_keywords_bengali(description2)
        if not keywords2:
            return 0.0
        
        set1 = set(k.lower() for k in keywords1)
        set2 = set(k.lower() for k in keywords2)
        
        intersection = len(set1.intersection(set2))
        union = len(set1.union(set2))
        
        return intersection / union if union > 0 else 0.0
        
    except Exception as e:
        print(f"Error calculating NLP similarity: {e}")
        return 0.0

def create_person_match_notification(post_id: str, post_type: str, author_id: str,
                                      match_id: str, match_data: dict, match_score: float,
                                      face_similarity: float = None, nlp_similarity: float = None):
    """Create notifications for both users when a match is found"""
    try:
        sb = get_supabase_client()
        if not sb:
            return
        
        # Get author details
        author_result = sb.table('users').select('fullName, phoneNumber').eq('id', author_id).single().execute()
        author_name = author_result.data.get('fullName', 'Unknown') if author_result.data else 'Unknown'
        author_phone = author_result.data.get('phoneNumber', '') if author_result.data else ''
        
        # Get match author details
        match_author_id = match_data.get('authorId')
        match_author_result = sb.table('users').select('fullName, phoneNumber').eq('id', match_author_id).single().execute()
        match_author_name = match_author_result.data.get('fullName', 'Unknown') if match_author_result.data else 'Unknown'
        match_author_phone = match_author_result.data.get('phoneNumber', '') if match_author_result.data else ''
        
        match_name = match_data.get('name', 'Unknown')
        match_location = match_data.get('location', 'Unknown')
        score_percent = int(match_score * 100)
        
        # Notification for original poster
        if post_type == 'lost':
            title1 = "🔍 Potential Match Found!"
            body1 = f"A person reported as FOUND in {match_location} matches your lost person '{match_name}' with {score_percent}% confidence."
        else:
            title1 = "🔍 Potential Owner Found!"
            body1 = f"Someone reported '{match_name}' as LOST in {match_location} — {score_percent}% match with your found person."
        
        create_notification(author_id, title1, body1, {
            'type': 'match_found',
            'match_post_id': match_id,
            'match_score': match_score,
            'face_similarity': face_similarity,
            'nlp_similarity': nlp_similarity,
            'contact_name': match_author_name,
            'contact_phone': match_author_phone,
            'match_type': 'person'
        })
        
        # Notification for matched post author
        if post_type == 'lost':
            title2 = "📢 Your Found Person May Have an Owner!"
            body2 = f"Someone reported '{match_name}' as LOST — {score_percent}% match with your found person."
        else:
            title2 = "📢 Your Lost Person May Be Found!"
            body2 = f"Someone reported '{match_name}' as FOUND — {score_percent}% match with your lost person."
        
        create_notification(match_author_id, title2, body2, {
            'type': 'match_found',
            'match_post_id': post_id,
            'match_score': match_score,
            'face_similarity': face_similarity,
            'nlp_similarity': nlp_similarity,
            'contact_name': author_name,
            'contact_phone': author_phone,
            'match_type': 'person'
        })
        
        # Store match record
        try:
            sb.table('post_matches').insert({
                'post_id_1': post_id,
                'post_id_2': match_id,
                'user_id_1': author_id,
                'user_id_2': match_author_id,
                'match_score': match_score,
                'face_similarity': face_similarity,
                'nlp_similarity': nlp_similarity,
                'status': 'pending',
                'user_1_contact_shared': True,
                'user_2_contact_shared': True
            }).execute()
        except Exception as e:
            # May fail if duplicate match already exists
            print(f"[WARNING] Could not store match record: {e}")
        
        print(f"[SUCCESS] Match notification sent (Score: {score_percent}%)")
        
    except Exception as e:
        print(f"[ERROR] Error creating notification: {e}")
        import traceback
        traceback.print_exc()

# ============================================================
# Face Search Endpoints
# ============================================================

@app.post("/search-face", response_model=FaceSearchResponse)
async def search_face(request: SearchRequest):
    """Search for similar faces by image URL"""
    if not supabase_initialized:
        raise HTTPException(status_code=503, detail="Supabase not initialized")
    
    try:
        query_image = ai_processor.download_image(request.imageUrl)
        query_embedding = ai_processor.extract_face_embedding(query_image)
        
        if not query_embedding:
            return FaceSearchResponse(
                matches=[],
                query_processed=False,
                message="No face detected in the query image"
            )
        
        matches = search_similar_faces(
            query_embedding=query_embedding,
            threshold=request.threshold,
            limit=request.limit
        )
        
        return FaceSearchResponse(
            matches=matches,
            query_processed=True,
            message=f"Found {len(matches)} potential matches"
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Search failed: {str(e)}")

@app.post("/search-by-image-upload")
async def search_by_image_upload(
    file: UploadFile = File(...),
    threshold: float = 0.5,
    limit: int = 5
):
    """Search by uploading an image file directly"""
    if not supabase_initialized:
        raise HTTPException(status_code=503, detail="Supabase not initialized")
    
    try:
        contents = await file.read()
        nparr = np.frombuffer(contents, np.uint8)
        image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        
        if image is None:
            raise HTTPException(status_code=400, detail="Invalid image file")
        
        query_embedding = ai_processor.extract_face_embedding(image)
        
        if not query_embedding:
            return {
                "matches": [],
                "query_processed": False,
                "message": "No face detected in the uploaded image"
            }
        
        matches = search_similar_faces(
            query_embedding=query_embedding,
            threshold=threshold,
            limit=limit
        )
        
        return {
            "matches": matches,
            "query_processed": True,
            "message": f"Found {len(matches)} potential matches"
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Search failed: {str(e)}")

# ============================================================
# Document Endpoints
# ============================================================

@app.post("/analyze-document")
async def analyze_document(doc: DocumentRequest, background_tasks: BackgroundTasks):
    """Analyze a document post — extract text via OCR and keywords via NLP"""
    if not supabase_initialized:
        raise HTTPException(status_code=503, detail="Supabase not initialized")
    
    background_tasks.add_task(process_document_background, doc)
    
    return {
        "status": "processing_started",
        "docId": doc.docId,
        "message": "Document is being processed in background"
    }

def process_document_background(doc: DocumentRequest):
    """Background task: process document with OCR + NLP and find matches"""
    print("=" * 60, flush=True)
    print(f"[START] Processing document: {doc.docId}", flush=True)
    print(f"[TYPE] {doc.doc_type} | Owner: {doc.owner_name}", flush=True)
    print("=" * 60, flush=True)
    
    try:
        # Step 1: AI Processing
        result = ai_processor.process_document(
            image_url=doc.imageUrl,
            description=doc.description or '',
            owner_name=doc.owner_name,
            doc_number=doc.doc_number
        )
        
        if not result['success']:
            print(f"[FAILED] Document processing failed: {result.get('error')}", flush=True)
            return
        
        print(f"[INFO] Keywords: {len(result['nlp_keywords'])}", flush=True)
        print(f"[INFO] OCR text length: {len(result.get('ocr_text', ''))}", flush=True)
        
        # Step 2: Store results
        store_document_data(
            doc_id=doc.docId,
            nlp_keywords=result['nlp_keywords']
        )
        print(f"[SUCCESS] Document data stored!", flush=True)
        
        # Step 3: Find matching documents
        print(f"\n[STEP 3] Searching for matching documents...", flush=True)
        try:
            find_and_notify_document_matches(
                doc_id=doc.docId,
                doc_type=doc.type,
                doc_category=doc.doc_type,
                author_id=doc.authorId,
                nlp_keywords=result['nlp_keywords'],
                owner_name=doc.owner_name,
                location=doc.location
            )
        except Exception as e:
            print(f"[WARNING] Document match search failed: {e}", flush=True)
        
        print(f"\n[COMPLETE] Document processing done: {doc.docId}\n", flush=True)
        
    except Exception as e:
        print(f"[ERROR] Document processing error: {e}", flush=True)
        import traceback
        traceback.print_exc(file=sys.stdout)

def find_and_notify_document_matches(doc_id: str, doc_type: str, doc_category: str,
                                      author_id: str, nlp_keywords: list,
                                      owner_name: str, location: str):
    """Find matching documents and notify users"""
    try:
        sb = get_supabase_client()
        if not sb:
            return
        
        opposite_type = 'found' if doc_type == 'lost' else 'lost'
        
        # Get all opposite-type documents of same category
        query = sb.table('documents').select('*').eq('type', opposite_type).eq('ai_processed', True)
        if doc_category:
            query = query.eq('doc_type', doc_category)
        
        result = query.execute()
        
        if not result.data:
            print(f"[INFO] No {opposite_type} documents of type {doc_category} found")
            return
        
        # Calculate similarity for each
        matches = []
        query_set = set(k.lower() for k in nlp_keywords if k)
        
        for other_doc in result.data:
            if str(other_doc['id']) == doc_id:
                continue
            
            other_keywords = other_doc.get('nlp_keywords', []) or []
            other_set = set(k.lower() for k in other_keywords if k)
            
            if not other_set or not query_set:
                continue
            
            # Jaccard similarity
            intersection = len(query_set.intersection(other_set))
            union = len(query_set.union(other_set))
            nlp_score = intersection / union if union > 0 else 0.0
            
            # Name matching bonus
            name_bonus = 0.0
            if owner_name and other_doc.get('owner_name'):
                if owner_name.lower() in other_doc['owner_name'].lower() or \
                   other_doc['owner_name'].lower() in owner_name.lower():
                    name_bonus = 0.3
            
            # Location bonus
            loc_bonus = 0.0
            if location and other_doc.get('location'):
                if location.lower() in other_doc['location'].lower():
                    loc_bonus = 0.1
            
            final_score = min(nlp_score + name_bonus + loc_bonus, 1.0)
            
            if final_score >= 0.2:
                matches.append({
                    'doc': other_doc,
                    'score': final_score,
                    'nlp_score': nlp_score
                })
        
        matches.sort(key=lambda x: x['score'], reverse=True)
        print(f"[SUCCESS] Found {len(matches)} matching documents")
        
        # Notify for top matches
        for match in matches[:3]:
            other_doc = match['doc']
            score_percent = int(match['score'] * 100)
            other_author_id = other_doc.get('authorId')
            
            if doc_type == 'lost':
                title1 = "📄 Document Match Found!"
                body1 = f"A {doc_category} found in {other_doc.get('location', 'unknown')} matches your lost document ({score_percent}% match)."
                title2 = "📄 Owner May Have Been Found!"
                body2 = f"Someone reported a lost {doc_category} that matches your found document ({score_percent}% match)."
            else:
                title1 = "📄 Your Document May Be Found!"
                body1 = f"A {doc_category} reported as lost matches your found document ({score_percent}% match)."
                title2 = "📄 Document Match Found!"
                body2 = f"Someone found a {doc_category} that matches your lost document ({score_percent}% match)."
            
            # Notify current user
            create_notification(author_id, title1, body1, {
                'type': 'document_match',
                'match_doc_id': str(other_doc['id']),
                'match_score': match['score'],
                'match_type': 'document'
            })
            
            # Notify other user
            if other_author_id:
                create_notification(other_author_id, title2, body2, {
                    'type': 'document_match',
                    'match_doc_id': doc_id,
                    'match_score': match['score'],
                    'match_type': 'document'
                })
            
            # Store document match
            try:
                sb.table('document_matches').insert({
                    'doc_id_1': doc_id,
                    'doc_id_2': str(other_doc['id']),
                    'user_id_1': author_id,
                    'user_id_2': other_author_id,
                    'match_score': match['score'],
                    'nlp_similarity': match['nlp_score'],
                    'status': 'pending'
                }).execute()
            except Exception as e:
                print(f"[WARNING] Could not store document match: {e}")
        
    except Exception as e:
        print(f"[ERROR] Document match error: {e}")

@app.post("/search-document")
async def search_document(request: DocumentSearchRequest):
    """Search for matching documents by text description"""
    if not supabase_initialized:
        raise HTTPException(status_code=503, detail="Supabase not initialized")
    
    try:
        # Extract keywords from search query
        combined_text = ' '.join(filter(None, [
            request.description,
            request.owner_name or '',
            request.doc_number or ''
        ]))
        keywords = ai_processor.extract_keywords_bengali(combined_text)
        
        if request.doc_number:
            keywords.append(request.doc_number)
        
        matches = search_similar_documents(
            keywords=keywords,
            doc_type=request.doc_type,
            limit=request.limit
        )
        
        return {
            "matches": matches,
            "query_processed": True,
            "keywords_used": keywords,
            "message": f"Found {len(matches)} matching documents"
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Document search failed: {str(e)}")


# ============================================================
# OCR & Suspicious Post Detection Endpoints
# ============================================================

class PostCheckRequest(BaseModel):
    text: str

@app.post("/api/ocr/extract")
async def api_ocr_extract(file: UploadFile = File(...)):
    """Synchronously extract Name, NID/Doc number, DOB, and Address from document image"""
    try:
        contents = await file.read()
        extracted = ai_processor.extract_ocr_from_file_bytes(contents)
        return extracted
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"OCR extraction failed: {str(e)}")

@app.post("/api/post/check")
async def api_post_check(request: PostCheckRequest):
    """Check post text for suspicious activity and return prediction"""
    try:
        prediction, score, review_required = ai_processor.predict_suspicious(request.text)
        return {
            "prediction": prediction,
            "score": score,
            "review_required": review_required
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Suspicious check failed: {str(e)}")

# ============================================================
# NLP Test Endpoint
# ============================================================


@app.post("/test-nlp")
async def test_nlp(text: str):
    """Test BNLP keyword extraction"""
    try:
        keywords = ai_processor.extract_keywords_bengali(text)
        entities = ai_processor.extract_entities_bengali(text)
        
        return {
            "original_text": text,
            "keywords": keywords,
            "entities": entities
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"NLP processing failed: {str(e)}")

# ============================================================
# Debug & Admin Endpoints
# ============================================================

@app.get("/debug/posts")
async def debug_posts():
    """Debug: check post processing status"""
    if not supabase_initialized:
        raise HTTPException(status_code=503, detail="Supabase not initialized")
    
    try:
        sb = get_supabase_client()
        
        result = sb.table('posts').select('*', count='exact').execute()
        ai_posts = sb.table('posts').select('id, name, type, ai_processed').eq('ai_processed', True).execute()
        unprocessed = sb.table('posts').select('id, name, type, imageUrl').eq('ai_processed', False).not_.is_('imageUrl', 'null').execute()
        matches_result = sb.table('post_matches').select('*').execute()
        notifications_result = sb.table('notifications').select('*').order('createdAt', desc=True).limit(10).execute()
        doc_result = sb.table('documents').select('*', count='exact').execute()
        
        return {
            "total_posts": result.count,
            "ai_processed_count": len(ai_posts.data),
            "unprocessed_count": len(unprocessed.data),
            "matches_count": len(matches_result.data),
            "notifications_count": len(notifications_result.data),
            "total_documents": doc_result.count,
            "ai_processed_posts": ai_posts.data[:5],
            "unprocessed_posts": unprocessed.data[:5],
            "matches": matches_result.data[:5],
            "recent_notifications": notifications_result.data
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Debug query failed: {str(e)}")

@app.post("/process-all-posts")
async def process_all_posts(background_tasks: BackgroundTasks, sync: bool = False):
    """Process all unprocessed person posts"""
    if not supabase_initialized:
        raise HTTPException(status_code=503, detail="Supabase not initialized")
    
    try:
        sb = get_supabase_client()
        result = sb.table('posts').select(
            'id, name, type, age, gender, location, phone, description, imageUrl, authorId'
        ).eq('ai_processed', False).not_.is_('imageUrl', 'null').execute()
        
        posts_to_process = result.data
        
        if not posts_to_process:
            return {"status": "success", "message": "No unprocessed posts found", "processed_count": 0}
        
        if sync:
            processed = 0
            for post in posts_to_process:
                try:
                    post_request = PostRequest(
                        postId=str(post['id']),
                        imageUrl=post['imageUrl'],
                        description=post.get('description', ''),
                        type=post['type'],
                        name=post['name'],
                        age=post.get('age'),
                        gender=post.get('gender'),
                        location=post.get('location'),
                        phone=post.get('phone'),
                        authorId=str(post['authorId'])
                    )
                    process_post_background(post_request)
                    processed += 1
                except Exception as e:
                    print(f"Error processing post {post['id']}: {e}")
            
            return {"status": "success", "message": f"Processed {processed}/{len(posts_to_process)} posts", "processed_count": processed}
        else:
            for post in posts_to_process:
                post_request = PostRequest(
                    postId=str(post['id']),
                    imageUrl=post['imageUrl'],
                    description=post.get('description', ''),
                    type=post['type'],
                    name=post['name'],
                    age=post.get('age'),
                    gender=post.get('gender'),
                    location=post.get('location'),
                    phone=post.get('phone'),
                    authorId=str(post['authorId'])
                )
                background_tasks.add_task(process_post_background, post_request)
            
            return {"status": "processing_started", "message": f"Processing {len(posts_to_process)} posts", "processed_count": len(posts_to_process)}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed: {str(e)}")

# ============================================================
# Match Management Endpoints
# ============================================================

@app.get("/my-matches")
async def get_my_matches(user_id: str):
    """Get all AI matches (person + document) for a user"""
    if not supabase_initialized:
        raise HTTPException(status_code=503, detail="Supabase not initialized")
    
    try:
        sb = get_supabase_client()
        
        # Person matches
        person_result = sb.table('post_matches').select(
            '*, post1:post_id_1(*), post2:post_id_2(*)'
        ).or_(f'user_id_1.eq.{user_id},user_id_2.eq.{user_id}').execute()
        
        matches = []
        for match in person_result.data:
            is_user_1 = match['user_id_1'] == user_id
            my_post = match['post1'] if is_user_1 else match['post2']
            other_post = match['post2'] if is_user_1 else match['post1']
            other_user_id = match['user_id_2'] if is_user_1 else match['user_id_1']
            
            other_user = None
            contact_shared = match['user_2_contact_shared'] if is_user_1 else match['user_1_contact_shared']
            
            if contact_shared:
                try:
                    user_result = sb.table('users').select('fullName, phoneNumber, email').eq('id', other_user_id).single().execute()
                    other_user = user_result.data
                except Exception:
                    pass
            
            matches.append({
                'match_id': match['id'],
                'match_type': 'person',
                'match_score': match['match_score'],
                'face_similarity': match.get('face_similarity'),
                'nlp_similarity': match.get('nlp_similarity'),
                'status': match['status'],
                'chat_enabled': match.get('chat_enabled', False),
                'my_post': my_post,
                'matched_post': other_post,
                'other_user': other_user,
                'contact_shared': contact_shared,
                'created_at': match['created_at']
            })
        
        # Document matches
        try:
            doc_result = sb.table('document_matches').select('*').or_(
                f'user_id_1.eq.{user_id},user_id_2.eq.{user_id}'
            ).execute()
            
            for match in doc_result.data:
                is_user_1 = match['user_id_1'] == user_id
                my_doc_id = match['doc_id_1'] if is_user_1 else match['doc_id_2']
                other_doc_id = match['doc_id_2'] if is_user_1 else match['doc_id_1']
                
                matches.append({
                    'match_id': match['id'],
                    'match_type': 'document',
                    'match_score': match['match_score'],
                    'nlp_similarity': match.get('nlp_similarity'),
                    'status': match.get('status', 'pending'),
                    'my_doc_id': my_doc_id,
                    'matched_doc_id': other_doc_id,
                    'created_at': match['created_at']
                })
        except Exception as e:
            print(f"[WARNING] Could not fetch document matches: {e}")
        
        return {"matches": matches, "total": len(matches)}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed: {str(e)}")

@app.post("/match/{match_id}/respond")
async def respond_to_match(match_id: str, user_id: str, response: str):
    """Confirm or reject a match"""
    if not supabase_initialized:
        raise HTTPException(status_code=503, detail="Supabase not initialized")
    
    if response not in ['confirmed', 'rejected']:
        raise HTTPException(status_code=400, detail="Response must be 'confirmed' or 'rejected'")
    
    try:
        sb = get_supabase_client()
        match = sb.table('post_matches').select('*').eq('id', match_id).single().execute()
        
        if not match.data:
            raise HTTPException(status_code=404, detail="Match not found")
        
        match_data = match.data
        
        if match_data['user_id_1'] != user_id and match_data['user_id_2'] != user_id:
            raise HTTPException(status_code=403, detail="Not authorized")
        
        sb.table('post_matches').update({
            'status': response,
            'updated_at': datetime.utcnow().isoformat()
        }).eq('id', match_id).execute()
        
        other_user_id = match_data['user_id_2'] if match_data['user_id_1'] == user_id else match_data['user_id_1']
        
        if response == 'confirmed':
            create_notification(other_user_id, '✅ Match Confirmed!', 
                              'The other person confirmed this match. Contact information is now shared.',
                              {'type': 'match_confirmed', 'match_id': match_id})
        else:
            create_notification(other_user_id, '❌ Match Declined',
                              'The other person declined this match.',
                              {'type': 'match_rejected', 'match_id': match_id})
        
        return {"status": "success", "message": f"Match {response}"}
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed: {str(e)}")

@app.post("/enable-chat/{match_id}")
async def enable_chat(match_id: str, user_id: str):
    """Enable chat and share contact for a match"""
    if not supabase_initialized:
        raise HTTPException(status_code=503, detail="Supabase not initialized")
    
    try:
        sb = get_supabase_client()
        match = sb.table('post_matches').select('*').eq('id', match_id).single().execute()
        
        if not match.data:
            raise HTTPException(status_code=404, detail="Match not found")
        
        match_data = match.data
        if match_data['user_id_1'] != user_id and match_data['user_id_2'] != user_id:
            raise HTTPException(status_code=403, detail="Not authorized")
        
        is_user_1 = match_data['user_id_1'] == user_id
        update_field = 'user_1_contact_shared' if is_user_1 else 'user_2_contact_shared'
        
        sb.table('post_matches').update({
            update_field: True,
            'chat_enabled': True,
            'updated_at': datetime.utcnow().isoformat()
        }).eq('id', match_id).execute()
        
        other_user_id = match_data['user_id_2'] if is_user_1 else match_data['user_id_1']
        create_notification(other_user_id, '📱 Contact Information Shared!',
                          'The other person shared their contact. You can now communicate directly.',
                          {'type': 'contact_shared', 'match_id': match_id})
        
        return {"status": "success", "message": "Chat enabled and contact shared"}
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed: {str(e)}")

# ============================================================
# Retry Failed Processing
# ============================================================

@app.post("/retry-failed")
async def retry_failed_processing(background_tasks: BackgroundTasks):
    """Retry all failed AI processing jobs"""
    if not supabase_initialized:
        raise HTTPException(status_code=503, detail="Supabase not initialized")
    
    try:
        sb = get_supabase_client()
        result = sb.table('failed_ai_processing').select('*').lt('retry_count', 5).execute()
        
        if not result.data:
            return {"status": "success", "message": "No failed jobs to retry", "count": 0}
        
        for job in result.data:
            post_request = PostRequest(
                postId=str(job['post_id']),
                imageUrl=job['image_url'],
                description=job.get('description', ''),
                type=job['type'],
                name=job['name'],
                age=job.get('age'),
                gender=job.get('gender'),
                location=job.get('location'),
                phone=job.get('phone'),
                authorId=str(job['author_id'])
            )
            background_tasks.add_task(process_post_background, post_request)
            
            # Increment retry count
            sb.table('failed_ai_processing').update({
                'retry_count': job['retry_count'] + 1,
                'last_retry_at': datetime.utcnow().isoformat()
            }).eq('id', job['id']).execute()
        
        return {"status": "processing_started", "message": f"Retrying {len(result.data)} jobs", "count": len(result.data)}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed: {str(e)}")

# ============================================================
# Run Server
# ============================================================

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run("main:app", host="0.0.0.0", port=port, reload=True)
