import os

from dotenv import load_dotenv
from sqlalchemy import URL, create_engine

load_dotenv()

url_banco = URL.create(
    drivername="postgresql+psycopg",
    username="erp",
    password=os.environ["POSTGRES_PASSWORD"],
    host=os.getenv("POSTGRES_HOST", "127.0.0.1"),
    port=5432,
    database="erp"
)

engine = create_engine(
    url_banco,
    connect_args={"connect_timeout": 5},
    pool_timeout=5,
)