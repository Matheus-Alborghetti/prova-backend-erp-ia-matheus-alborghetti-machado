import asyncio
from fastapi import FastAPI
from routers.resumo_pedido import router as resumo_pedido_router
from routers.produtos import router as produtos_router
from routers.auth import router as auth_router
from routers.assistente import router as assistente_router

app = FastAPI()
app.include_router(resumo_pedido_router)
app.include_router(produtos_router)
app.include_router(auth_router)
app.include_router(assistente_router)