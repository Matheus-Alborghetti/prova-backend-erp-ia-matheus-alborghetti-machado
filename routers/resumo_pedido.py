import asyncio
from fastapi import APIRouter

router = APIRouter()

async def consultar_estoque(pedido_id: int):
    await asyncio.sleep(0.5)
    return {"pedido_id": pedido_id, "disponivel": True}

async def consultar_financeiro(pedido_id: int):
    await asyncio.sleep(1.2)
    return {"pedido_id": pedido_id, "pagamento confirmado": True}

async def consultar_cliente(pedido_id: int):
    await asyncio.sleep(0.2)
    return {"pedido_id": pedido_id, "cliente": "Maria Silva"}

async def consultar_com_timeout(consulta, pedido_id: int):
    max_tentativas = 2
    for tentativa in range(1, max_tentativas + 1):
        try:
            return await asyncio.wait_for(consulta(pedido_id), timeout=0.7)
        except TimeoutError:
            if tentativa == max_tentativas:
                return {"erro": "Timeout", 'tentativas': tentativa}

@router.get("/pedidos/{pedido_id}/resumo")
async def get_pedido_resumo(pedido_id: int):
    estoque, financeiro, cliente = await asyncio.gather(
        consultar_com_timeout(consultar_estoque, pedido_id),
        consultar_com_timeout(consultar_financeiro, pedido_id),
        consultar_com_timeout(consultar_cliente, pedido_id)
    )
    return {
        "pedido_id": pedido_id,
        "resumo": {
            "estoque": estoque,
            "financeiro": financeiro,
            "cliente": cliente
        }
    }