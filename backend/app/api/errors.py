from app.schemas.api import Problem


class Conflict(Exception):
    def __init__(self, code, message, status=409, run_id=None, retryable=False):
        self.status = status
        self.problem = Problem(code=code, message=message, run_id=run_id, retryable=retryable)
