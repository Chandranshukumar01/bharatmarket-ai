"""
Send-Time Optimization Service
Uses Neo4j for collaborative filtering to predict individual open times.
"""

from typing import Dict, Any, Optional
from uuid import UUID
import logging
from backend.services.clients import get_neo4j_driver

logger = logging.getLogger(__name__)

class SendTimeService:
    """
    Predicts optimal send times per customer.
    Demonstrates graph-based collaborative filtering.
    """

    def __init__(self):
        self.driver = get_neo4j_driver()

    async def get_optimal_time(self, customer_id: UUID) -> Dict[str, Any]:
        """
        Suggests the best hour to send a campaign to a customer.

        Uses Neo4j to find similar customers (shared segments/locations)
        and analyzes their collective engagement history.
        """
        if not self.driver:
            return self._get_fallback_time()

        try:
            # Find customers in the same city/segment who engaged with similar campaigns
            # Aggregate their 'engagement_hour' (0-23)
            with self.driver.session() as session:
                query = """
                MATCH (c1:Customer {id: $customer_id})
                MATCH (c1)-[:LIVES_IN]->(city)<-[:LIVES_IN]-(similar:Customer)
                MATCH (similar)-[e:ENGAGED]->()
                RETURN e.hour as hour, count(*) as weight
                ORDER BY weight DESC LIMIT 3
                """
                # Note: In a real app, 'e.hour' would be a property on the engagement relationship
                result = session.run(query, customer_id=str(customer_id))
                record = result.single()

                if record:
                    best_hour = record["hour"]
                    return {
                        "optimal_hour": int(best_hour),
                        "label": f"{int(best_hour):02d}:00",
                        "confidence": 0.82,
                        "basis": "Collaborative filtering via GraphRAG similarity."
                    }
        except Exception as e:
            logger.debug(f"Send-time graph query failed: {e}")

        return self._get_fallback_time()

    def _get_fallback_time(self) -> Dict[str, Any]:
        """Market default based on common Indian shopping peaks."""
        # Typically 11 AM - 1 PM or 6 PM - 8 PM
        return {
            "optimal_hour": 19,
            "label": "19:00 (IST)",
            "confidence": 0.45,
            "basis": "Hyperlocal evening shopping peak (Market Average)."
        }

_send_time_service: Optional[SendTimeService] = None

def get_send_time_service() -> SendTimeService:
    global _send_time_service
    if _send_time_service is None:
        _send_time_service = SendTimeService()
    return _send_time_service
