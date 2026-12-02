import os
import logging

from dotenv import load_dotenv
from redis import Redis
from redis.exceptions import RedisError
from rq import Queue, SimpleWorker
from rq.timeouts import TimerDeathPenalty
from tarefas import LIMITE_ESTOQUE_BAIXO, verificar_estoque_baixo

load_dotenv()

redis_fila = Redis.from_url(
    os.getenv("REDIS_URL", "redis://127.0.0.1:6379/0"),
)

fila_estoque = Queue(
    "estoque",
    connection=redis_fila,
    serializer="json",
    default_timeout=30,
)

logger = logging.getLogger(__name__)


def enfileirar_alerta_estoque(produto_id: int, quantidade: int) -> None:
    if quantidade >= LIMITE_ESTOQUE_BAIXO:
        return

    try:
        fila_estoque.enqueue(verificar_estoque_baixo, produto_id)
    except RedisError:
        logger.exception(
            "Não foi possível enfileirar o alerta do produto %s",
            produto_id,
        )


if __name__ == "__main__":
    class WorkerLocal(SimpleWorker):
        death_penalty_class = TimerDeathPenalty

    worker = WorkerLocal(
        [fila_estoque],
        connection=redis_fila,
        serializer="json",
    )
    worker.work(burst=True)