from __future__ import annotations

from datetime import datetime
from typing import Any, Optional


def get_base():
    try:
        from sqlalchemy.orm import DeclarativeBase  # type: ignore
    except Exception:
        return None

    class Base(DeclarativeBase):
        pass

    return Base


Base = get_base()


def _utcnow() -> datetime:
    return datetime.utcnow()


def _json_type():
    try:
        from sqlalchemy import JSON  # type: ignore

        return JSON
    except Exception:
        return None


JSONType = _json_type()


if Base is not None:
    try:
        from sqlalchemy import DateTime, Float, Integer, String, Text  # type: ignore
        from sqlalchemy.orm import Mapped, mapped_column  # type: ignore

        class CampaignRun(Base):
            __tablename__ = "campaign_runs"

            id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
            created_at: Mapped[datetime] = mapped_column(DateTime(timezone=False), default=_utcnow, index=True)

            city: Mapped[str] = mapped_column(String(64), index=True)
            festival: Mapped[str] = mapped_column(String(128), index=True)
            business_type: Mapped[str] = mapped_column(String(64), index=True)
            budget: Mapped[float] = mapped_column(Float)
            language: Mapped[str] = mapped_column(String(32), index=True)

            message: Mapped[str] = mapped_column(Text)
            cultural_score: Mapped[float] = mapped_column(Float)
            expected_roi: Mapped[float] = mapped_column(Float)

            draft_json: Mapped[Optional[Any]] = mapped_column(JSONType, nullable=True)  # type: ignore[arg-type]
            validation_json: Mapped[Optional[Any]] = mapped_column(JSONType, nullable=True)  # type: ignore[arg-type]
            raw_json: Mapped[Optional[Any]] = mapped_column(JSONType, nullable=True)  # type: ignore[arg-type]

        class PredictionRun(Base):
            __tablename__ = "prediction_runs"

            id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
            created_at: Mapped[datetime] = mapped_column(DateTime(timezone=False), default=_utcnow, index=True)

            city: Mapped[str] = mapped_column(String(64), index=True)
            festival: Mapped[str] = mapped_column(String(128), index=True)
            business_type: Mapped[str] = mapped_column(String(64), index=True)
            historical_avg_daily_sales: Mapped[float] = mapped_column(Float)

            expected_uplift_percent: Mapped[float] = mapped_column(Float)
            confidence: Mapped[float] = mapped_column(Float)
            model_used: Mapped[str] = mapped_column(String(64))

            raw_json: Mapped[Optional[Any]] = mapped_column(JSONType, nullable=True)  # type: ignore[arg-type]

    except Exception:
        CampaignRun = None  # type: ignore
        PredictionRun = None  # type: ignore
else:
    CampaignRun = None  # type: ignore
    PredictionRun = None  # type: ignore
