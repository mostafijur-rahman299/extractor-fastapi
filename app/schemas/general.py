from pydantic import BaseModel
from typing import Dict, Any

class ExtractionResult(BaseModel):
    user_id: int
    document_type: str
    fields: Dict[str, Any]
    raw_text: str
