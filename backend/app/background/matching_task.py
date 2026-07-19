"""
Matching Engine background worker task.
Executes similarity computations asynchronously outside the request-response thread.
"""
async def execute_matching_job(report_id: str, is_lost: bool) -> None:
    """
    Asynchronously queries candidate reports, scores them, and updates matches.
    """
    # TODO: Run matching logic via match_service
    pass
