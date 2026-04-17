"""Database Invariant tests.

2026 Industrial Standard: Verifies ORM constraints, schema definitions,
and architectural invariants at the database level.
"""

import pytest
import uuid
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import declarative_base

from backend.core.db.models import (
    Base,
    Business,
    CampaignRun,
    CampaignOutcome,
    ABTest,
    ABTestEvent,
    Customer,
)

# Skip tests if models are not loaded (e.g. if sqlalchemy is partially absent)
pytestmark = pytest.mark.skipif(
    Base is None, reason="SQLAlchemy models not loaded"
)

@pytest.mark.persistence
class TestDatabaseInvariants:
    """[DB-01] Validates database schema invariants and constraints."""

    def test_model_table_names(self):
        """[DB-01.1] Verify critical table names match specifications."""
        assert CampaignRun.__tablename__ == "campaign_runs"
        assert CampaignOutcome.__tablename__ == "campaign_outcomes"
        assert ABTestEvent.__tablename__ == "ab_test_events"

    def test_abtest_unique_constraint_definition(self):
        """[DB-01.2] Verify ABTestEvent has the unique assignment constraint."""
        table_args = getattr(ABTestEvent, "__table_args__", None)
        assert table_args is not None, "ABTestEvent must have __table_args__"
        
        has_unique_assignment = False
        for arg in table_args:
            if hasattr(arg, "name") and arg.name == "unique_user_test_assignment":
                has_unique_assignment = True
                # Check that it covers 'test_id' and 'user_id'
                columns = [c.name if hasattr(c, "name") else c for c in arg.columns]
                assert set(columns) == {"test_id", "user_id"}
                
        assert has_unique_assignment, "Missing unique_user_test_assignment constraint"

    def test_campaign_relationships(self):
        """[DB-01.3] Verify CampaignRun to CampaignOutcome relationship setup."""
        # Check reverse relationship
        assert hasattr(CampaignRun, "outcomes")
        assert hasattr(CampaignOutcome, "campaign_run")

    def test_customer_segmentation_defaults(self):
        """[DB-01.4] Verify segmentation field defaults on Customer."""
        # We can inspect the default values defined on the class mappings
        total_orders_col = Customer.total_orders.property.columns[0]
        assert total_orders_col.default.arg == 0
        
        pref_lang_col = Customer.preferred_language.property.columns[0]
        assert pref_lang_col.default.arg == "hi"

    @pytest.mark.asyncio
    async def test_cascading_deletes(self):
        """[DB-01.5] Verify cascading deletion configurations for business dependents."""
        # We ensure ondelete='CASCADE' is specified for Business children
        customer_business_fk = list(Customer.business_id.property.columns[0].foreign_keys)[0]
        assert customer_business_fk.ondelete == "CASCADE"
        
        abtest_business_fk = list(ABTest.business_id.property.columns[0].foreign_keys)[0]
        assert abtest_business_fk.ondelete == "CASCADE"
