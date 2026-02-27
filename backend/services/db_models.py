from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, List, Optional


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
        from sqlalchemy import (
            Boolean,
            DateTime,
            Float,
            ForeignKey,
            Integer,
            String,
            Text,
        )  # type: ignore
        from sqlalchemy.orm import Mapped, mapped_column, relationship  # type: ignore
        from sqlalchemy.types import Uuid  # type: ignore

        class Business(Base):
            __tablename__ = "businesses"

            id: Mapped[uuid.UUID] = mapped_column(
                Uuid, primary_key=True, default=uuid.uuid4
            )
            name: Mapped[str] = mapped_column(String(100), index=True)
            created_at: Mapped[datetime] = mapped_column(
                DateTime(timezone=True), default=_utcnow
            )

            customers: Mapped[list["Customer"]] = relationship(
                "Customer", back_populates="business", cascade="all, delete-orphan"
            )
            segments: Mapped[list["CustomerSegment"]] = relationship(
                "CustomerSegment",
                back_populates="business",
                cascade="all, delete-orphan",
            )

        class Customer(Base):
            __tablename__ = "customers"

            id: Mapped[uuid.UUID] = mapped_column(
                Uuid, primary_key=True, default=uuid.uuid4
            )
            business_id: Mapped[uuid.UUID] = mapped_column(
                ForeignKey("businesses.id", ondelete="CASCADE"), index=True
            )
            name: Mapped[str] = mapped_column(String(100), index=True)
            email: Mapped[Optional[str]] = mapped_column(String(255), index=True)
            phone: Mapped[Optional[str]] = mapped_column(String(20), index=True)

            # Segmentation data
            total_orders: Mapped[int] = mapped_column(Integer, default=0)
            total_revenue: Mapped[float] = mapped_column(Float, default=0.0)
            avg_order_value: Mapped[float] = mapped_column(Float, default=0.0)
            first_order_at: Mapped[Optional[datetime]] = mapped_column(
                DateTime(timezone=True)
            )
            last_order_at: Mapped[Optional[datetime]] = mapped_column(
                DateTime(timezone=True)
            )
            preferred_language: Mapped[str] = mapped_column(String(10), default="hi")
            city_tier: Mapped[Optional[int]] = mapped_column(Integer)
            discount_usage_count: Mapped[int] = mapped_column(Integer, default=0)
            discount_usage_rate: Mapped[float] = mapped_column(Float, default=0.0)

            created_at: Mapped[datetime] = mapped_column(
                DateTime(timezone=True), default=_utcnow
            )

            business: Mapped["Business"] = relationship(
                "Business", back_populates="customers"
            )
            orders: Mapped[list["Order"]] = relationship(
                "Order", back_populates="customer", cascade="all, delete-orphan"
            )
            memberships: Mapped[list["CustomerSegmentMembership"]] = relationship(
                "CustomerSegmentMembership",
                back_populates="customer",
                cascade="all, delete-orphan",
            )

        class Order(Base):
            __tablename__ = "orders"

            id: Mapped[uuid.UUID] = mapped_column(
                Uuid, primary_key=True, default=uuid.uuid4
            )
            customer_id: Mapped[uuid.UUID] = mapped_column(
                ForeignKey("customers.id", ondelete="CASCADE"), index=True
            )
            amount: Mapped[float] = mapped_column(Float)
            discount_amount: Mapped[float] = mapped_column(Float, default=0.0)
            created_at: Mapped[datetime] = mapped_column(
                DateTime(timezone=True), default=_utcnow
            )

            customer: Mapped["Customer"] = relationship(
                "Customer", back_populates="orders"
            )

        class CustomerSegment(Base):
            __tablename__ = "customer_segments"

            segment_id: Mapped[uuid.UUID] = mapped_column(
                Uuid, primary_key=True, default=uuid.uuid4
            )
            business_id: Mapped[uuid.UUID] = mapped_column(
                ForeignKey("businesses.id", ondelete="CASCADE"), index=True
            )

            name: Mapped[str] = mapped_column(String(100))
            description: Mapped[Optional[str]] = mapped_column(Text)
            segment_type: Mapped[str] = mapped_column(
                String(20), default="auto"
            )  # auto, manual, custom

            criteria: Mapped[dict] = mapped_column(JSONType, default=dict)

            customer_count: Mapped[int] = mapped_column(Integer, default=0)
            estimated_revenue: Mapped[Optional[float]] = mapped_column(Float)
            avg_customer_value: Mapped[Optional[float]] = mapped_column(Float)

            total_campaigns_sent: Mapped[int] = mapped_column(Integer, default=0)
            avg_open_rate: Mapped[Optional[float]] = mapped_column(Float)
            avg_click_rate: Mapped[Optional[float]] = mapped_column(Float)
            avg_conversion_rate: Mapped[Optional[float]] = mapped_column(Float)

            is_active: Mapped[bool] = mapped_column(Boolean, default=True)
            created_at: Mapped[datetime] = mapped_column(
                DateTime(timezone=True), default=_utcnow
            )
            updated_at: Mapped[datetime] = mapped_column(
                DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
            )
            last_calculated_at: Mapped[Optional[datetime]] = mapped_column(
                DateTime(timezone=True)
            )

            business: Mapped["Business"] = relationship(
                "Business", back_populates="segments"
            )
            memberships: Mapped[list["CustomerSegmentMembership"]] = relationship(
                "CustomerSegmentMembership",
                back_populates="segment",
                cascade="all, delete-orphan",
            )

        class CustomerSegmentMembership(Base):
            __tablename__ = "customer_segment_memberships"

            membership_id: Mapped[uuid.UUID] = mapped_column(
                Uuid, primary_key=True, default=uuid.uuid4
            )
            customer_id: Mapped[uuid.UUID] = mapped_column(
                ForeignKey("customers.id", ondelete="CASCADE"), index=True
            )
            segment_id: Mapped[uuid.UUID] = mapped_column(
                ForeignKey("customer_segments.segment_id", ondelete="CASCADE"),
                index=True,
            )

            match_score: Mapped[float] = mapped_column(Float, default=1.0)
            match_reasons: Mapped[Optional[list]] = mapped_column(JSONType)

            added_at: Mapped[datetime] = mapped_column(
                DateTime(timezone=True), default=_utcnow
            )
            last_verified_at: Mapped[datetime] = mapped_column(
                DateTime(timezone=True), default=_utcnow
            )

            customer: Mapped["Customer"] = relationship(
                "Customer", back_populates="memberships"
            )
            segment: Mapped["CustomerSegment"] = relationship(
                "CustomerSegment", back_populates="memberships"
            )

        class CampaignEngagement(Base):
            __tablename__ = "campaign_engagements"

            id: Mapped[uuid.UUID] = mapped_column(
                Uuid, primary_key=True, default=uuid.uuid4
            )
            campaign_id: Mapped[int] = mapped_column(
                ForeignKey("campaign_runs.id", ondelete="CASCADE"), index=True
            )
            customer_id: Mapped[uuid.UUID] = mapped_column(
                ForeignKey("customers.id", ondelete="CASCADE"), index=True
            )
            engagement_type: Mapped[str] = mapped_column(
                String(20)
            )  # open, click, conversion
            value: Mapped[float] = mapped_column(
                Float, default=0.0
            )  # revenue if conversion
            created_at: Mapped[datetime] = mapped_column(
                DateTime(timezone=True), default=_utcnow
            )

        class LTVPrediction(Base):
            __tablename__ = "ltv_predictions"

            id: Mapped[uuid.UUID] = mapped_column(
                Uuid, primary_key=True, default=uuid.uuid4
            )
            customer_id: Mapped[uuid.UUID] = mapped_column(
                ForeignKey("customers.id", ondelete="CASCADE"), index=True, unique=True
            )
            predicted_90d_spend: Mapped[float] = mapped_column(Float)
            confidence_score: Mapped[float] = mapped_column(Float)
            last_order_date: Mapped[datetime] = mapped_column(DateTime(timezone=True))
            created_at: Mapped[datetime] = mapped_column(
                DateTime(timezone=True), default=_utcnow
            )

        class ABTest(Base):
            __tablename__ = "ab_tests"

            id: Mapped[uuid.UUID] = mapped_column(
                Uuid, primary_key=True, default=uuid.uuid4
            )
            business_id: Mapped[uuid.UUID] = mapped_column(
                ForeignKey("businesses.id", ondelete="CASCADE"), index=True
            )
            name: Mapped[str] = mapped_column(String(100))
            status: Mapped[str] = mapped_column(
                String(20), default="active"
            )  # active, completed
            winner_variant_id: Mapped[Optional[uuid.UUID]] = mapped_column(
                Uuid, nullable=True
            )
            created_at: Mapped[datetime] = mapped_column(
                DateTime(timezone=True), default=_utcnow
            )

        class ABTestVariant(Base):
            __tablename__ = "ab_test_variants"

            id: Mapped[uuid.UUID] = mapped_column(
                Uuid, primary_key=True, default=uuid.uuid4
            )
            test_id: Mapped[uuid.UUID] = mapped_column(
                ForeignKey("ab_tests.id", ondelete="CASCADE"), index=True
            )
            offer_details: Mapped[dict] = mapped_column(JSONType)
            send_count: Mapped[int] = mapped_column(Integer, default=0)
            conversion_count: Mapped[int] = mapped_column(Integer, default=0)
            revenue_sum: Mapped[float] = mapped_column(Float, default=0.0)

        class ScheduledCampaign(Base):
            __tablename__ = "scheduled_campaigns"

            id: Mapped[uuid.UUID] = mapped_column(
                Uuid, primary_key=True, default=uuid.uuid4
            )
            business_id: Mapped[uuid.UUID] = mapped_column(
                ForeignKey("businesses.id", ondelete="CASCADE"), index=True
            )
            segment_id: Mapped[Optional[uuid.UUID]] = mapped_column(
                ForeignKey("customer_segments.segment_id", ondelete="SET NULL"),
                nullable=True,
            )
            scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
            status: Mapped[str] = mapped_column(
                String(20), default="pending"
            )  # pending, sent, failed
            retry_count: Mapped[int] = mapped_column(Integer, default=0)
            created_at: Mapped[datetime] = mapped_column(
                DateTime(timezone=True), default=_utcnow
            )

        class CampaignRun(Base):
            __tablename__ = "campaign_runs"

            id: Mapped[int] = mapped_column(
                Integer, primary_key=True, autoincrement=True
            )
            created_at: Mapped[datetime] = mapped_column(
                DateTime(timezone=False), default=_utcnow, index=True
            )

            city: Mapped[str] = mapped_column(String(64), index=True)
            festival: Mapped[str] = mapped_column(String(128), index=True)
            business_type: Mapped[str] = mapped_column(String(64), index=True)
            budget: Mapped[float] = mapped_column(Float)
            language: Mapped[str] = mapped_column(String(32), index=True)

            message: Mapped[str] = mapped_column(Text)
            cultural_score: Mapped[float] = mapped_column(Float)
            expected_roi: Mapped[float] = mapped_column(Float)

            draft_json: Mapped[Optional[Any]] = mapped_column(JSONType, nullable=True)  # type: ignore[arg-type]
            validation_json: Mapped[Optional[Any]] = mapped_column(
                JSONType, nullable=True
            )  # type: ignore[arg-type]
            raw_json: Mapped[Optional[Any]] = mapped_column(JSONType, nullable=True)  # type: ignore[arg-type]

        class CampaignOutcome(Base):
            __tablename__ = "campaign_outcomes"

            id: Mapped[int] = mapped_column(
                Integer, primary_key=True, autoincrement=True
            )
            campaign_run_id: Mapped[int] = mapped_column(
                Integer, ForeignKey("campaign_runs.id"), index=True
            )
            timestamp: Mapped[datetime] = mapped_column(
                DateTime(timezone=False), default=_utcnow, index=True
            )

            # Core metrics
            impressions: Mapped[int] = mapped_column(Integer, default=0)
            clicks: Mapped[int] = mapped_column(Integer, default=0)
            conversions: Mapped[int] = mapped_column(Integer, default=0)  # Sales
            revenue: Mapped[float] = mapped_column(Float, default=0.0)  # INR
            spend: Mapped[float] = mapped_column(Float, default=0.0)  # Ad spend

            # Engagement
            engagement_score: Mapped[float] = mapped_column(Float, default=0.0)

            # Metadata
            channel: Mapped[str] = mapped_column(
                String(32), default="unknown"
            )  # whatsapp, sms, email
            city: Mapped[str] = mapped_column(String(64), index=True)

            # Relationship
            campaign_run: Mapped["CampaignRun"] = relationship(
                "CampaignRun", back_populates="outcomes"
            )

        # Add relationship to CampaignRun
        CampaignRun.outcomes = relationship(
            "CampaignOutcome", back_populates="campaign_run", lazy="dynamic"
        )

        class PromptTestResult(Base):
            __tablename__ = "prompt_test_results"

            id: Mapped[int] = mapped_column(
                Integer, primary_key=True, autoincrement=True
            )
            campaign_run_id: Mapped[int] = mapped_column(
                Integer, ForeignKey("campaign_runs.id"), index=True
            )

            # Prompt variant info
            variant_name: Mapped[str] = mapped_column(
                String(50), nullable=False, index=True
            )

            # Performance metrics
            roas: Mapped[float] = mapped_column(
                Float, default=0.0
            )  # Return on ad spend
            conversion_rate: Mapped[float] = mapped_column(Float, default=0.0)
            ctr: Mapped[float] = mapped_column(Float, default=0.0)  # Click-through rate

            # Metadata
            timestamp: Mapped[datetime] = mapped_column(
                DateTime(timezone=False), default=_utcnow, index=True
            )
            business_type: Mapped[str] = mapped_column(String(50), index=True)
            city: Mapped[str] = mapped_column(String(64), index=True)

            # Relationship
            campaign_run: Mapped["CampaignRun"] = relationship(
                "CampaignRun", back_populates="prompt_tests"
            )

        # Add relationship to CampaignRun
        CampaignRun.prompt_tests = relationship(
            "PromptTestResult", back_populates="campaign_run", lazy="dynamic"
        )

        class PredictionRun(Base):
            __tablename__ = "prediction_runs"

            id: Mapped[int] = mapped_column(
                Integer, primary_key=True, autoincrement=True
            )
            created_at: Mapped[datetime] = mapped_column(
                DateTime(timezone=False), default=_utcnow, index=True
            )

            city: Mapped[str] = mapped_column(String(64), index=True)
            festival: Mapped[str] = mapped_column(String(128), index=True)
            business_type: Mapped[str] = mapped_column(String(64), index=True)
            historical_avg_daily_sales: Mapped[float] = mapped_column(Float)

            expected_uplift_percent: Mapped[float] = mapped_column(Float)
            confidence: Mapped[float] = mapped_column(Float)
            model_used: Mapped[str] = mapped_column(String(64))

            raw_json: Mapped[Optional[Any]] = mapped_column(JSONType, nullable=True)  # type: ignore[arg-type]

        class IntelligenceCache(Base):
            __tablename__ = "intelligence_cache"

            key: Mapped[str] = mapped_column(String(64), primary_key=True)
            data: Mapped[dict] = mapped_column(JSONType, nullable=False)
            updated_at: Mapped[datetime] = mapped_column(
                DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
            )

        class ForecastPrediction(Base):
            """Stores forecast predictions for accuracy tracking."""

            __tablename__ = "forecast_predictions"

            id: Mapped[int] = mapped_column(
                Integer, primary_key=True, autoincrement=True
            )
            created_at: Mapped[datetime] = mapped_column(
                DateTime(timezone=False), default=_utcnow, index=True
            )

            city: Mapped[str] = mapped_column(String(64), index=True)
            business_type: Mapped[str] = mapped_column(String(50), index=True)
            metric: Mapped[str] = mapped_column(String(32), index=True)

            # Forecast data (stored as JSON arrays)
            forecast_values: Mapped[List[float]] = mapped_column(
                JSONType, nullable=False
            )
            forecast_dates: Mapped[List[str]] = mapped_column(
                JSONType, nullable=False
            )  # ISO format dates

            # Base TimeGPT values for comparison
            base_values: Mapped[Optional[List[float]]] = mapped_column(
                JSONType, nullable=True
            )

            calibration_applied: Mapped[bool] = mapped_column(default=True)

            # Relationship to actuals
            actuals: Mapped[List["ForecastActual"]] = relationship(
                "ForecastActual", back_populates="prediction", lazy="dynamic"
            )

        class ForecastActual(Base):
            """Stores actual values for forecast accuracy comparison."""

            __tablename__ = "forecast_actuals"

            id: Mapped[int] = mapped_column(
                Integer, primary_key=True, autoincrement=True
            )
            prediction_id: Mapped[int] = mapped_column(
                Integer, ForeignKey("forecast_predictions.id"), index=True
            )

            date: Mapped[datetime] = mapped_column(DateTime(timezone=False), index=True)
            actual_value: Mapped[float] = mapped_column(Float, nullable=False)
            recorded_at: Mapped[datetime] = mapped_column(
                DateTime(timezone=False), default=_utcnow
            )

            # Relationship
            prediction: Mapped["ForecastPrediction"] = relationship(
                "ForecastPrediction", back_populates="actuals"
            )

    except Exception:
        CampaignRun = None  # type: ignore
        CampaignOutcome = None  # type: ignore
        PromptTestResult = None  # type: ignore
        PredictionRun = None  # type: ignore
        ForecastPrediction = None  # type: ignore
        ForecastActual = None  # type: ignore
else:
    CampaignRun = None  # type: ignore
    CampaignOutcome = None  # type: ignore
    PromptTestResult = None  # type: ignore
    PredictionRun = None  # type: ignore
    ForecastPrediction = None  # type: ignore
    ForecastActual = None  # type: ignore
