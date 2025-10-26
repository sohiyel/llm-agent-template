"""API route registrations."""

from fastapi import APIRouter

from .chat import router as chat_router
from .rag import router as rag_router
from .status import router as status_router

api_router = APIRouter()
api_router.include_router(status_router, prefix="", tags=["status"])
api_router.include_router(chat_router, prefix="", tags=["chat"])
api_router.include_router(rag_router, prefix="", tags=["rag"])
