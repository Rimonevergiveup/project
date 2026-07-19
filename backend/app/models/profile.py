"""
User Profile database model.
"""
class Profile:
    """
    Profile database entity mappings.
    Represents the 'profiles' table in Supabase/PostgreSQL.
    """
    def __init__(self, id: str, username: str, email: str, avatar_url: str = None) -> None:
        self.id = id
        self.username = username
        self.email = email
        self.avatar_url = avatar_url

    # TODO: Add SQLAlchemy/ORM mapping attributes
