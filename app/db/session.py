from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from app.core.config import get_settings


class Base(DeclarativeBase):
    pass


engine = create_engine(get_settings().database_url,
                       pool_size = 5 ,
                       max_overflow = 5 ,
                       pool_timeout = 30 ,
                       pool_recycle = 1800 ,
                       pool_pre_ping=True ,
                       )

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db():
    with SessionLocal() as db:
        yield db
