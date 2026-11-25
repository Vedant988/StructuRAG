"""Route definitions package."""

from structurag.api.routes.system import router as system_router
from structurag.api.routes.ocr import router as ocr_router
from structurag.api.routes.rag import router as rag_router

__all__ = ["system_router", "ocr_router", "rag_router"]
