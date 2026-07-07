"""
Supabase Configuration for Find People Backend
Handles both person and document related operations
"""
import os
from dotenv import load_dotenv
from supabase import create_client, Client
import numpy as np
from datetime import datetime

load_dotenv()

# Global Supabase client
supabase: Client = None

def initialize_supabase():
    """Initialize Supabase client with service_role key (preferred) or anon key"""
    global supabase
    
    try:
        if supabase:
            return True
            
        url = os.environ.get('SUPABASE_URL')
        # Prefer service key for backend operations (bypasses RLS)
        key = os.environ.get('SUPABASE_SERVICE_KEY')
        
        if not key or key == 'your_service_role_key_here':
            key = os.environ.get('SUPABASE_ANON_KEY')
            print("[WARNING] Using ANON_KEY - some operations may fail due to RLS")
            print("[WARNING] Set SUPABASE_SERVICE_KEY in .env for full functionality")
        else:
            print("[INFO] Using SERVICE_ROLE key - full access enabled")
        
        if not url or not key:
            print("Supabase credentials not found in environment variables")
            return False
        
        supabase = create_client(url, key)
        print("Supabase initialized successfully!")
        return True
        
    except Exception as e:
        print(f"Supabase initialization error: {str(e)}")
        return False

def get_supabase_client():
    """Get Supabase client instance"""
    global supabase
    if supabase is None:
        initialize_supabase()
    return supabase

# ============================================================
# Person Post Functions
# ============================================================

def store_face_embedding(post_id: str, face_embedding: list, nlp_keywords: list, 
                         user_data: dict, image_url: str):
    """
    Store face embedding and metadata in Supabase posts table
    """
    sb = get_supabase_client()
    if not sb:
        raise Exception("Supabase not initialized")
    
    update_data = {
        'face_embedding': face_embedding if face_embedding else None,
        'nlp_keywords': nlp_keywords,
        'ai_processed': True,
        'ai_processed_at': datetime.utcnow().isoformat(),
    }
    
    # Only update fields that have values (don't overwrite with None)
    optional_fields = {
        'imageUrl': image_url,
        'type': user_data.get('type'),
        'name': user_data.get('name'),
        'age': user_data.get('age'),
        'gender': user_data.get('gender'),
        'location': user_data.get('location'),
        'phone': user_data.get('phone'),
        'description': user_data.get('description'),
        'status': user_data.get('status'),
    }
    
    for key, value in optional_fields.items():
        if value is not None:
            update_data[key] = value
    
    sb.table('posts').update(update_data).eq('id', post_id).execute()
    return True

def search_similar_faces(query_embedding: list, threshold: float = 0.5, limit: int = 5):
    """
    Search for similar faces using Supabase RPC (pgvector)
    Uses the match_faces function defined in SQL
    """
    sb = get_supabase_client()
    if not sb:
        raise Exception("Supabase not initialized")
    
    try:
        print(f"[SEARCH] Searching with threshold: {threshold}, limit: {limit}")
        print(f"[SEARCH] Query embedding length: {len(query_embedding)}")
        
        # Check how many AI-processed posts exist
        count_result = sb.table('posts').select('id', count='exact').eq('ai_processed', True).execute()
        print(f"[STATS] Total AI-processed posts in database: {count_result.count}")
        
        # Call the match_faces RPC function
        result = sb.rpc('match_faces', {
            'query_embedding': query_embedding,
            'match_threshold': threshold,
            'match_count': limit
        }).execute()
        
        print(f"[SUCCESS] RPC call successful, results: {len(result.data)}")
        
        matches = []
        for row in result.data:
            matches.append({
                'id': row['id'],
                'similarity': row['similarity'],
                'data': row['data']
            })
        
        return matches
        
    except Exception as e:
        print(f"[ERROR] Error in face search: {e}")
        import traceback
        traceback.print_exc()
        return []

# ============================================================
# Document Functions
# ============================================================

def store_document_data(doc_id: str, nlp_keywords: list):
    """Store AI-processed data for a document"""
    sb = get_supabase_client()
    if not sb:
        raise Exception("Supabase not initialized")
    
    sb.table('documents').update({
        'nlp_keywords': nlp_keywords,
        'ai_processed': True,
        'ai_processed_at': datetime.utcnow().isoformat(),
    }).eq('id', doc_id).execute()
    
    return True

def search_similar_documents(keywords: list, doc_type: str = None, limit: int = 10):
    """
    Search for similar documents using keyword matching
    Returns documents that share keywords with the query
    """
    sb = get_supabase_client()
    if not sb:
        raise Exception("Supabase not initialized")
    
    try:
        query = sb.table('documents').select('*').eq('ai_processed', True)
        
        if doc_type:
            query = query.eq('doc_type', doc_type)
        
        result = query.limit(limit).execute()
        
        # Calculate keyword similarity for each result
        matches = []
        query_set = set(k.lower() for k in keywords if k)
        
        for doc in result.data:
            doc_keywords = doc.get('nlp_keywords', []) or []
            doc_set = set(k.lower() for k in doc_keywords if k)
            
            if not doc_set or not query_set:
                continue
            
            # Jaccard similarity
            intersection = len(query_set.intersection(doc_set))
            union = len(query_set.union(doc_set))
            similarity = intersection / union if union > 0 else 0.0
            
            if similarity > 0.1:  # Minimum threshold
                matches.append({
                    'id': str(doc['id']),
                    'similarity': similarity,
                    'data': {
                        'type': doc.get('type'),
                        'doc_type': doc.get('doc_type'),
                        'owner_name': doc.get('owner_name'),
                        'doc_number': doc.get('doc_number'),
                        'location': doc.get('location'),
                        'imageUrl': doc.get('imageUrl'),
                        'description': doc.get('description'),
                        'phone': doc.get('phone'),
                        'authorId': doc.get('authorId'),
                    }
                })
        
        # Sort by similarity
        matches.sort(key=lambda x: x['similarity'], reverse=True)
        return matches[:limit]
        
    except Exception as e:
        print(f"[ERROR] Error in document search: {e}")
        import traceback
        traceback.print_exc()
        return []

# ============================================================
# Notification Functions
# ============================================================

def create_notification(user_id: str, title: str, body: str, data: dict = None):
    """Create a notification for a user"""
    sb = get_supabase_client()
    if not sb:
        return
    
    try:
        sb.table('notifications').insert({
            'user_id': user_id,
            'title': title,
            'body': body,
            'data': data,
            'is_read': False,
        }).execute()
    except Exception as e:
        print(f"[ERROR] Failed to create notification: {e}")

def cosine_similarity_between_vectors(vec1: list, vec2: list) -> float:
    """Calculate cosine similarity between two vectors"""
    a = np.array(vec1)
    b = np.array(vec2)
    
    dot_product = np.dot(a, b)
    norm_a = np.linalg.norm(a)
    norm_b = np.linalg.norm(b)
    
    if norm_a == 0 or norm_b == 0:
        return 0.0
    
    return float(dot_product / (norm_a * norm_b))
