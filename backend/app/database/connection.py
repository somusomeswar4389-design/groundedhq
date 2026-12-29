from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from sqlalchemy.orm import declarative_base, sessionmaker

from app.core.config import(
    POSTGRES_DB,
    POSTGRES_USER,
    POSTGRES_PASSWORD
)
DATABASE_URL = URL.create(
    drivername="postgresql+psycopg",
    username=POSTGRES_USER,
    password=POSTGRES_PASSWORD,
    host="localhost",
    port=5432,
    database=POSTGRES_DB
)

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping = True
)

SessionLocal = sessionmaker(
    bind = engine,
    autoflush = False,
    autocommit = False
)

Base = declarative_base()