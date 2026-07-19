"""
Found Report database model.
"""
class FoundReport:
    """
    FoundReport database entity mappings.
    Represents the 'found_reports' table in Supabase/PostgreSQL.
    Includes support for vectors (embeddings).
    """
    def __init__(
        self,
        id: str,
        reporter_id: str,
        title: str,
        description: str,
        description_embedding: list = None,
        face_embedding: list = None
    ) -> None:
        self.id = id
        self.reporter_id = reporter_id
        self.title = title
        self.description = description
        self.description_embedding = description_embedding
        self.face_embedding = face_embedding

    # TODO: Add vector and ORM mappings
