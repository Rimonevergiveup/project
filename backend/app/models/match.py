"""
Match relationship database model.
"""
class Match:
    """
    Match database entity mappings.
    Tracks match links, confidence scores, and confirmation status.
    """
    def __init__(
        self,
        id: str,
        lost_report_id: str,
        found_report_id: str,
        similarity_score: float,
        is_confirmed: bool = False
    ) -> None:
        self.id = id
        self.lost_report_id = lost_report_id
        self.found_report_id = found_report_id
        self.similarity_score = similarity_score
        self.is_confirmed = is_confirmed

    # TODO: Add ORM mapping attributes
