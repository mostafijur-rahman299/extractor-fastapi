from fastapi import FastAPI
from app.routes.lc_extractor import router as lc_extractor_router

app = FastAPI(title="Document Extractor API", description="API for extracting information from documents")

# Register routers
app.include_router(lc_extractor_router)
