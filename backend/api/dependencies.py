import os
import uuid
from functools import lru_cache
from typing import Optional, Callable

from fastapi import HTTPException, Request, status, Depends

# =============================================================================
# Reset Registry (Phase 6) - Explicit reset tracking
# =============================================================================

_RESET_REGISTRY: list[Callable[[], None]] = []

def register_reset(fn: Callable[[], None]) -> None:
    """Register a reset function for singleton cleanup.
    
    Usage:
        @register_reset
        def reset_my_service():
            _my_service_instance = None
    
    Uses: @test-runner-validator, @senior-backend-dev
    """
    _RESET_REGISTRY.append(fn)

def reset_singletons():
    """Reset all cached singletons via registry and legacy paths.
    
    Uses: @test-runner-validator, @senior-backend-dev
    """
    # Run registered reset functions
    for fn in _RESET_REGISTRY:
        try:
            fn()
        except Exception:
            pass  # Continue even if one reset fails
    
    # Legacy reset paths (gradually migrate to registry)
    from config.settings import get_settings
    get_settings.cache_clear()
    get_vector_store.cache_clear()
    get_neo4j_driver_cached.cache_clear()
    
    # Client & Service caches
    try:
        from backend.services.clients import get_redis_client, get_neo4j_driver, get_chroma_client
        get_redis_client.cache_clear()
        get_neo4j_driver.cache_clear()
        get_chroma_client.cache_clear()
    except ImportError:
        pass

    try:
        from backend.services.vector_store.embeddings import get_embedding_service, get_gemini_embedding_service
        # Safely clear cache if function has lru_cache
        if hasattr(get_embedding_service, 'cache_clear'):
            get_embedding_service.cache_clear()
        if hasattr(get_gemini_embedding_service, 'cache_clear'):
            get_gemini_embedding_service.cache_clear()
    except ImportError:
        pass

    try:
        from backend.services.config_loader import load_cities, load_festivals
        load_cities.cache_clear()
        load_festivals.cache_clear()
    except ImportError:
        pass

    try:
        from backend.services.vector_store.factory import get_vector_store as get_vs_raw
        get_vs_raw.cache_clear()
    except ImportError:
        pass

    try:
        from backend.models.campaign.graph import build_campaign_workflow
        build_campaign_workflow.cache_clear()
    except ImportError:
        pass

    # Global instances
    try:
        import backend.services.auth_security
        backend.services.auth_security._auth_security_instance = None
        backend.services.auth_security._session_security_instance = None
    except ImportError:
        pass

    try:
        import backend.services.auto_optimizer
        backend.services.auto_optimizer._auto_optimizer = None
    except ImportError:
        pass

    try:
        import backend.services.intelligence_engine
        backend.services.intelligence_engine._intelligence_engine = None
    except ImportError:
        pass

    try:
        import backend.services.observability
        backend.services.observability.observability = None
    except ImportError:
        pass
        
    try:
        from backend.services.lazy_loader import loader
        loader.reset_all()
    except ImportError:
        pass


def get_current_user(request: Request) -> str:
    """Dependency to get the current authenticated user ID with security hardening.
    
    Uses: @security-audit, @industrial-grade
    """
    user_id = getattr(request.state, "user_id", None)
    if not user_id:
        app_env = (os.getenv("APP_ENV") or "development").lower()
        test_mode = (os.getenv("TEST_MODE") or "false").lower() == "true"
        
        # INDUSTRIAL-GRADE SECURITY: Strictly block bypass in production-like environments
        if any(prod_str in app_env for prod_str in ["prod", "stage", "live"]):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required in production environment."
            )
            
        # Development/Test bypass (2026 Sandbox Strictness)
        if app_env == "development" and test_mode:
            return "mock_user_123"
            
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, 
            detail="User authentication failed. No user_id in request state."
        )
    return user_id


def get_current_business(request: Request) -> uuid.UUID:
    """Dependency to get the current business context."""
    # Prefer trusted middleware-injected business context when available.
    state_business_id = getattr(request.state, "business_id", None)
    if state_business_id:
        try:
            return uuid.UUID(str(state_business_id))
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid business ID format"
            )

    biz_id = request.headers.get("x-business-id")
    if not biz_id:
        app_env = (os.getenv("APP_ENV") or "development").lower()
        test_mode = (os.getenv("TEST_MODE") or "false").lower() == "true"
        
        # 2026 SaaS Best Practice: Fail closed in non-development environments
        if app_env != "development" and not test_mode:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, 
                detail="Missing x-business-id header"
            )
            
        # Default business for demo/development purposes only
        return uuid.UUID("00000000-0000-0000-0000-000000000001")
    try:
        return uuid.UUID(biz_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid business ID format"
        )


# =============================================================================
# Cached Singleton Dependencies (Phase 5)
# =============================================================================

@lru_cache(maxsize=1)
def get_vector_store():
    """Get or create cached ChromaDB vector store.
    
    Uses: @deep-thinker, @senior-backend-dev
    """
    from backend.services.vector_store.chroma_store import ChromaVectorStore
    return ChromaVectorStore()


@lru_cache(maxsize=1)
def get_neo4j_driver_cached():
    """Get or create cached Neo4j driver.
    
    Uses: @deep-thinker, @senior-backend-dev, @data-engineer
    """
    from backend.services.clients import get_neo4j_driver
    return get_neo4j_driver()


def get_search_service():
    """Get search service with injected dependencies.
    
    Uses: @deep-thinker, @senior-backend-dev
    """
    from backend.services.search_service import SemanticSearchService
    from backend.services.vector_store.embeddings import get_embedding_service
    return SemanticSearchService(
        vector_store=get_vector_store(),
        embedding_service=get_embedding_service()
    )


def get_graph_service():
    """Get graph service with injected Neo4j driver.
    
    Uses: @deep-thinker, @senior-backend-dev, @data-engineer
    """
    from backend.services.graphrag import GraphService
    return GraphService(neo4j_driver=get_neo4j_driver_cached())


# =============================================================================
# Singleton Reset Helpers (for testing)
# =============================================================================

def reset_vector_store():
    """Reset only vector store cache."""
    get_vector_store.cache_clear()


def reset_neo4j_driver():
    """Reset only Neo4j driver cache."""
    get_neo4j_driver_cached.cache_clear()
