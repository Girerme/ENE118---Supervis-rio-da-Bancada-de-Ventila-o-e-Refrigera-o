from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from database.models import Measurement, init_db


class HistoryRepository:
    """Camada de persistência e consulta ao histórico via SQLAlchemy ORM."""

    def __init__(self):
        self.engine = init_db()
        self.Session = sessionmaker(bind=self.engine, expire_on_commit=False)

    def save_batch(self, readings: list[dict], timestamp: datetime | None = None):
        """Salva um lote de leituras: [{'tag': 've.temperatura', 'value': 24.5, 'unit': '°C'}, ...]."""
        ts = timestamp or datetime.now()
        rows = [
            Measurement(
                timestamp=ts,
                tag=item["tag"],
                value=float(item["value"]),
                unit=item.get("unit", ""),
            )
            for item in readings
        ]
        if not rows:
            return
        with self.Session() as session:
            session.add_all(rows)
            session.commit()

    def query(
        self,
        tag: str,
        start_dt: datetime | None = None,
        end_dt: datetime | None = None,
        limit: int = 500,
    ) -> list[Measurement]:
        """Consulta medições filtrando por variável e intervalo de data/hora."""
        stmt = select(Measurement).where(Measurement.tag == tag)
        if start_dt is not None:
            stmt = stmt.where(Measurement.timestamp >= start_dt)
        if end_dt is not None:
            stmt = stmt.where(Measurement.timestamp <= end_dt)
        stmt = stmt.order_by(Measurement.timestamp.asc()).limit(limit)

        with self.Session() as session:
            return list(session.scalars(stmt).all())

    def list_tags(self) -> list[str]:
        """Retorna todas as tags já registradas no banco."""
        stmt = select(Measurement.tag).distinct().order_by(Measurement.tag.asc())
        with self.Session() as session:
            return list(session.scalars(stmt).all())