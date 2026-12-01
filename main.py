import asyncio
from fastapi import FastAPI
from routers.resumo_pedido import router as resumo_pedido_router

app = FastAPI()
app.include_router(resumo_pedido_router)