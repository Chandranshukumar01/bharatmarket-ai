"""Neo4j Graph Revenue Attribution Schema & Utilities."""

import logging
from datetime import datetime
from typing import Any, Dict, Optional

from backend.services.clients import get_neo4j_driver

logger = logging.getLogger(__name__)


async def init_attribution_schema():
    """Initialize constraints and indexes for revenue attribution."""
    driver = get_neo4j_driver()
    if not driver:
        logger.warning("Neo4j driver not available. Skipping schema init.")
        return

    with driver.session() as session:
        # Constraints for uniqueness
        session.run(
            "CREATE CONSTRAINT IF NOT EXISTS FOR (c:Customer) REQUIRE c.id IS UNIQUE"
        )
        session.run(
            "CREATE CONSTRAINT IF NOT EXISTS FOR (ca:Campaign) REQUIRE ca.id IS UNIQUE"
        )
        session.run(
            "CREATE CONSTRAINT IF NOT EXISTS FOR (p:Product) REQUIRE p.id IS UNIQUE"
        )
        session.run(
            "CREATE CONSTRAINT IF NOT EXISTS FOR (pu:Purchase) REQUIRE pu.id IS UNIQUE"
        )

        # Indexes for performance
        session.run("CREATE INDEX IF NOT EXISTS FOR (c:Customer) ON (c.email)")
        session.run("CREATE INDEX IF NOT EXISTS FOR (ca:Campaign) ON (ca.name)")

    logger.info("✅ Neo4j Attribution Schema initialized")


async def record_saw_campaign(
    customer_id: str,
    campaign_id: str,
    customer_data: Optional[Dict] = None,
    campaign_data: Optional[Dict] = None,
    engagement_data: Optional[Dict] = None,
):
    """Record that a customer saw a campaign."""
    driver = get_neo4j_driver()
    if not driver:
        return

    engagement = engagement_data or {}
    now = datetime.utcnow().isoformat()

    query = """
    MERGE (c:Customer {id: $customer_id})
    SET c += $customer_props
    MERGE (ca:Campaign {id: $campaign_id})
    SET ca += $campaign_props
    MERGE (c)-[r:SAW]->(ca)
    SET r.timestamp = $timestamp,
        r.open_rate = $open_rate,
        r.click_rate = $click_rate,
        r.engagement_score = $engagement_score
    """

    with driver.session() as session:
        session.run(
            query,
            customer_id=str(customer_id),
            customer_props=customer_data or {},
            campaign_id=str(campaign_id),
            campaign_props=campaign_data or {},
            timestamp=now,
            open_rate=engagement.get("open_rate", 0.0),
            click_rate=engagement.get("click_rate", 0.0),
            engagement_score=engagement.get("score", 0.1),
        )


async def record_purchase(
    customer_id: str,
    purchase_id: str,
    amount: float,
    product_id: str,
    product_data: Optional[Dict] = None,
):
    """Record a purchase by a customer."""
    driver = get_neo4j_driver()
    if not driver:
        return

    now = datetime.utcnow().isoformat()

    query = """
    MERGE (c:Customer {id: $customer_id})
    MERGE (p:Product {id: $product_id})
    SET p += $product_props
    MERGE (pu:Purchase {id: $purchase_id})
    SET pu.amount = $amount,
        pu.timestamp = $timestamp
    MERGE (c)-[:MADE]->(pu)
    MERGE (pu)-[:OF]->(p)
    """

    with driver.session() as session:
        session.run(
            query,
            customer_id=str(customer_id),
            product_id=str(product_id),
            product_props=product_data or {},
            purchase_id=str(purchase_id),
            amount=float(amount),
            timestamp=now,
        )


async def record_campaign_node(campaign_id: str, campaign_data: Dict[str, Any]):
    """Record or update a campaign node in the graph."""
    driver = get_neo4j_driver()
    if not driver:
        return

    query = """
    MERGE (ca:Campaign {id: $campaign_id})
    SET ca += $campaign_props
    """
    with driver.session() as session:
        session.run(query, campaign_id=str(campaign_id), campaign_props=campaign_data)
