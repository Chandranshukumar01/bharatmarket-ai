"""SQLAlchemy models for BharatMarket AI.

Consolidated from services/db_models.py
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, List, Optional


def get_base():
    try:
        from sqlalchemy.orm import DeclarativeBase  # type: ignore
    except ImportError:
        # SQLAlchemy not installed - expected in some deployment modes
        return None
    except Exception as e:
        # Unexpected error - log and re-raise for visibility
        import logging

        logger = logging.getLogger(__name__)
        logger.error(
            f"Unexpected error importing SQLAlchemy DeclarativeBase: {type(e).__name__}: {e}"
        )
        raise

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
    if JSONType is None:
        raise RuntimeError("SQLAlchemy JSON type unavailable while ORM base is active")
    try:
        from sqlalchemy import (
            Boolean,
            DateTime,
            Float,
            ForeignKey,
            Integer,
            String,
            Text,
            UniqueConstraint,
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
            name: Mapped[str] = mapped_column(String(100), default="")
            description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
            offer_details: Mapped[Optional[dict]] = mapped_column(
                JSONType, nullable=True
            )
            traffic_weight: Mapped[float] = mapped_column(Float, default=1.0)
            traffic_percentage: Mapped[float] = mapped_column(Float, default=100.0)
            # Alias fields for compatibility
            impressions: Mapped[int] = mapped_column(Integer, default=0)
            conversions: Mapped[int] = mapped_column(Integer, default=0)
            total_conversion_value: Mapped[float] = mapped_column(Float, default=0.0)
            # Legacy field aliases
            send_count: Mapped[int] = mapped_column(Integer, default=0)
            conversion_count: Mapped[int] = mapped_column(Integer, default=0)
            revenue_sum: Mapped[float] = mapped_column(Float, default=0.0)

        class ABTestEvent(Base):
            __tablename__ = "ab_test_events"

            id: Mapped[uuid.UUID] = mapped_column(
                Uuid, primary_key=True, default=uuid.uuid4
            )
            test_id: Mapped[uuid.UUID] = mapped_column(
                ForeignKey("ab_tests.id", ondelete="CASCADE"), index=True
            )
            variant_id: Mapped[uuid.UUID] = mapped_column(
                ForeignKey("ab_test_variants.id", ondelete="CASCADE"), index=True
            )
            user_id: Mapped[Optional[str]] = mapped_column(
                String(255), nullable=True, index=True
            )
            event_type: Mapped[str] = mapped_column(
                String(50), default="assignment"
            )  # assignment, conversion
            value: Mapped[float] = mapped_column(Float, default=0.0)
            created_at: Mapped[datetime] = mapped_column(
                DateTime(timezone=True), default=_utcnow
            )

            # Industry 2026: Prevent duplicate assignments with database constraint
            __table_args__ = (
                UniqueConstraint(
                    "test_id", "user_id", name="unique_user_test_assignment"
                ),
            )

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

            business_id: Mapped[Optional[uuid.UUID]] = mapped_column(
                ForeignKey("businesses.id", ondelete="CASCADE"), index=True
            )
            is_erased: Mapped[bool] = mapped_column(Boolean, default=False)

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

        class GrievanceTicket(Base):
            """Automated ticket lifecycle for DPDP Section 12(4)."""

            __tablename__ = "grievance_tickets"

            id: Mapped[str] = mapped_column(
                String(32), primary_key=True
            )  # GRV-YYYYMMDD-XXXX
            user_id: Mapped[str] = mapped_column(String(255), index=True)
            category: Mapped[str] = mapped_column(String(64))
            status: Mapped[str] = mapped_column(
                String(20), default="OPEN", index=True
            )  # OPEN, RESOLVED, ESCALATED
            sla_deadline: Mapped[datetime] = mapped_column(DateTime(timezone=True))
            description: Mapped[str] = mapped_column(Text)
            resolution_note: Mapped[Optional[str]] = mapped_column(Text)
            created_at: Mapped[datetime] = mapped_column(
                DateTime(timezone=True), default=_utcnow
            )

        class OptimizationAction(Base):
            """Full transparency trace for AI control loops (2026 standard)."""

            __tablename__ = "optimization_actions"

            id: Mapped[uuid.UUID] = mapped_column(
                Uuid, primary_key=True, default=uuid.uuid4
            )
            campaign_id: Mapped[int] = mapped_column(
                ForeignKey("campaign_runs.id", ondelete="CASCADE"), index=True
            )
            attribute: Mapped[str] = mapped_column(String(64))  # budget, roas
            old_value: Mapped[float] = mapped_column(Float)
            new_value: Mapped[float] = mapped_column(Float)
            reason: Mapped[str] = mapped_column(Text)
            risk_score: Mapped[float] = mapped_column(Float, default=0.0)
            applied_at: Mapped[datetime] = mapped_column(
                DateTime(timezone=True), default=_utcnow
            )

        class OptimizationOutbox(Base):
            """Transactional Outbox for distributed optimization events.

            Implements the Transactional Outbox pattern for atomic consistency
            between database and external systems (Redis, persistence layer).
            """

            __tablename__ = "optimization_outbox"

            id: Mapped[int] = mapped_column(
                Integer, primary_key=True, autoincrement=True
            )
            campaign_id: Mapped[int] = mapped_column(
                Integer, nullable=False, index=True
            )
            action_type: Mapped[str] = mapped_column(
                String(50), nullable=False
            )  # optimization_applied, optimization_pending
            payload: Mapped[dict] = mapped_column(
                JSONType, nullable=False
            )  # Event payload
            created_at: Mapped[datetime] = mapped_column(
                DateTime(timezone=True), default=_utcnow
            )
            processed_at: Mapped[Optional[datetime]] = mapped_column(
                DateTime(timezone=True), nullable=True
            )
            retry_count: Mapped[int] = mapped_column(Integer, default=0)

        class DriftRecord(Base):
            """Persisted drift monitoring data for long-term trend analysis."""

            __tablename__ = "drift_records"
            id: Mapped[uuid.UUID] = mapped_column(
                Uuid, primary_key=True, default=uuid.uuid4
            )
            predicted: Mapped[float] = mapped_column(Float)
            actual: Mapped[float] = mapped_column(Float)
            mae_at_time: Mapped[float] = mapped_column(Float)
            drift_ratio: Mapped[float] = mapped_column(Float, default=0.0)
            drift_detected: Mapped[bool] = mapped_column(Boolean, default=False)
            window_size: Mapped[int] = mapped_column(Integer, default=50)
            created_at: Mapped[datetime] = mapped_column(
                DateTime(timezone=True), default=_utcnow
            )

        class HealIncident(Base):
            """Persisted self-healing incident for reliability audits."""

            __tablename__ = "heal_incidents"
            id: Mapped[uuid.UUID] = mapped_column(
                Uuid, primary_key=True, default=uuid.uuid4
            )
            service_name: Mapped[str] = mapped_column(String(100), index=True)
            failure_count: Mapped[int] = mapped_column(Integer)
            action_taken: Mapped[str] = mapped_column(
                String(50)
            )  # heal, fallback, skip
            success: Mapped[bool] = mapped_column(Boolean)
            error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
            fallback_level: Mapped[Optional[str]] = mapped_column(
                String(20), nullable=True
            )
            created_at: Mapped[datetime] = mapped_column(
                DateTime(timezone=True), default=_utcnow
            )

        class ConsentAudit(Base):
            """Audit trail for user consent operations (GDPR/CCPA compliance)."""

            __tablename__ = "consent_audits"

            id: Mapped[uuid.UUID] = mapped_column(
                Uuid, primary_key=True, default=uuid.uuid4
            )
            user_id: Mapped[str] = mapped_column(String(100), index=True)
            purpose: Mapped[str] = mapped_column(
                String(50), index=True
            )  # marketing, analytics, etc.
            status: Mapped[str] = mapped_column(
                String(50)
            )  # granted, withdrawn, pending
            ip_address: Mapped[Optional[str]] = mapped_column(String(45), nullable=True)
            user_agent: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
            audit_hash: Mapped[Optional[str]] = mapped_column(
                String(64), nullable=True, index=True
            )
            granted_at: Mapped[Optional[datetime]] = mapped_column(
                DateTime(timezone=True), nullable=True
            )
            expires_at: Mapped[Optional[datetime]] = mapped_column(
                DateTime(timezone=True), nullable=True
            )
            full_version: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
            created_at: Mapped[datetime] = mapped_column(
                DateTime(timezone=True), default=_utcnow
            )

        class OptimizationRun(Base):
            """Record of optimization algorithm runs and results."""

            __tablename__ = "optimization_runs"

            id: Mapped[uuid.UUID] = mapped_column(
                Uuid, primary_key=True, default=uuid.uuid4
            )
            campaign_id: Mapped[int] = mapped_column(
                ForeignKey("campaign_runs.id", ondelete="CASCADE"), index=True
            )
            algorithm: Mapped[str] = mapped_column(
                String(50)
            )  # budget_allocator, roas_optimizer
            status: Mapped[str] = mapped_column(
                String(20)
            )  # pending, running, completed, failed
            input_params: Mapped[dict] = mapped_column(JSONType, default=dict)
            results: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)
            error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
            started_at: Mapped[datetime] = mapped_column(
                DateTime(timezone=True), default=_utcnow
            )
            completed_at: Mapped[Optional[datetime]] = mapped_column(
                DateTime(timezone=True), nullable=True
            )

    except Exception:
        CampaignRun = None  # type: ignore
        CampaignOutcome = None  # type: ignore
        PromptTestResult = None  # type: ignore
        PredictionRun = None  # type: ignore
        ForecastPrediction = None  # type: ignore
        ForecastActual = None  # type: ignore
        ABTestEvent = None  # type: ignore
        ConsentAudit = None  # type: ignore
        OptimizationRun = None  # type: ignore
else:
    CampaignRun = None  # type: ignore
    CampaignOutcome = None  # type: ignore
    PromptTestResult = None  # type: ignore
    PredictionRun = None  # type: ignore
    ForecastPrediction = None  # type: ignore
    ForecastActual = None  # type: ignore
    ABTestEvent = None  # type: ignore
    ConsentAudit = None  # type: ignore
    OptimizationRun = None  # type: ignore
