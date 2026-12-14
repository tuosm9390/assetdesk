from fastapi import APIRouter

from app.api.v1 import admin, assets, auth, kb, licenses, ops, sla, tickets, users

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(assets.router)
api_router.include_router(licenses.router)
api_router.include_router(tickets.router)
api_router.include_router(sla.router)
api_router.include_router(kb.router)
api_router.include_router(ops.router)
api_router.include_router(admin.router)
