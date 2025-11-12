from pydantic import BaseModel


class OperatorDefinition(BaseModel):
    id: int
    name: str
    endpoint: str
    timeout_ms: int
    retry_times: int
