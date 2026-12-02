from datetime import datetime

from sqlalchemy import Column, DateTime, Float, Integer, String, create_engine
from sqlalchemy.orm import declarative_base

from config.settings import DB_PATH

Base = declarative_base()


class Measurement(Base):
    """Registro histórico de medições das variáveis da bancada."""

    __tablename__ = "measurements"

    id = Column(Integer, primary_key=True, autoincrement=True)
    timestamp = Column(DateTime, default=datetime.now, index=True, nullable=False)
    tag = Column(String(64), index=True, nullable=False)
    value = Column(Float, nullable=False)
    unit = Column(String(16), default="", nullable=False)


def get_engine():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    return create_engine(f"sqlite:///{DB_PATH}", echo=False, future=True)


def init_db():
    engine = get_engine()
    Base.metadata.create_all(engine)
    return engine