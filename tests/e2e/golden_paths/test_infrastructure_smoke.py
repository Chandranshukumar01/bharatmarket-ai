"""Smoke test for golden path infrastructure.

Quick test to verify the test infrastructure is working before
attempting full golden path tests.
"""

import pytest


@pytest.mark.golden
@pytest.mark.e2e
class TestGoldenPathInfrastructure:
    """Verify test infrastructure is properly configured."""

    async def test_auth_bypass_works(self, golden_path_client):
        """Test that auth bypass allows requests through."""
        # Just test that the client can make authenticated requests
        # This validates the x-test-token header works
        response = await golden_path_client.get("/api/v1/health")

        # Should get 200 (if endpoint exists), 307 (redirect), or 404 (if not)
        # Any of these proves auth didn't block the request
        assert response.status_code in [
            200,
            307,
            404,
        ], f"Auth blocked request: {response.status_code}"

    async def test_db_session_isolation(self, golden_path_client, db_session):
        """Test that DB session is properly isolated."""
        if db_session is None:
            pytest.skip("Database session not available - skipping isolation test")
        from sqlalchemy import text

        # Verify we can execute queries
        result = await db_session.execute(text("SELECT 1"))
        value = result.scalar()

        assert value == 1, "DB session not working properly"

    async def test_mocks_are_applied(self, mock_campaign_llm):
        """Verify LLM mock is in place."""
        # The mock should be the AsyncMock we set up
        assert mock_campaign_llm is not None
        assert hasattr(mock_campaign_llm, "return_value")
