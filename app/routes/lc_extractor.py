from fastapi import APIRouter, UploadFile, File
from app.services.lc_extractor import extract_lc
from app.schemas.general import ExtractionResult
import tempfile
import os
import uuid

router = APIRouter()

@router.post("/extract_lc")
async def extract_lc_route(file: UploadFile = File(...), user_id: int = 123):
    """Extract labor contract information from uploaded PDF file.
    
    Args:
        file: The uploaded PDF file
        user_id: ID of the user requesting extraction
        
    Returns:
        Dictionary containing extracted fields and metadata
    """
    # Create temporary file for processing
    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
        content = await file.read()
        tmp.write(content)
        file_path = tmp.name

    try:
        # Process file synchronously
        result = extract_lc(file_path, user_id)
        return result
    except Exception as e:
        # Clean up temp file on error only if it still exists
        # (the service might have already removed it)
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
        except OSError:
            # File might have been removed already, ignore the error
            pass
        raise e
