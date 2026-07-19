"""
Supabase client initialization and helper wrappers.
"""
from supabase import create_client, Client
from app.config import get_settings

settings = get_settings()

class SupabaseService:
    """
    Initializes and holds the Supabase SDK client wrapper.
    """
    def __init__(self) -> None:
        self.client: Client = create_client(
            supabase_url=settings.SUPABASE_URL,
            supabase_key=settings.supabase_key
        )

    def get_client(self) -> Client:
        """
        Returns the Supabase SDK Client wrapper.
        """
        return self.client
