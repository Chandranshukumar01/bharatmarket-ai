"""
Service Registry for bharatmarket-ai

Centralizes all service registrations with explicit dependencies.
Replaces scattered @lru_cache and global singletons.
"""

from __future__ import annotations

from backend.di.container import ServiceContainer, get_container


def register_core_services(container: ServiceContainer) -> None:
    """Register infrastructure services (Redis, DB clients)."""
    from backend.services.clients import get_redis_client, get_chroma_client, get_neo4j_driver
    
    container.register("redis_client", get_redis_client, singleton=True)
    container.register("chroma_client", get_chroma_client, singleton=True)
    container.register("neo4j_driver", get_neo4j_driver, singleton=True)


def register_vector_services(container: ServiceContainer) -> None:
    """Register vector store and embedding services."""
    from backend.services.vector_store.embeddings import UnifiedEmbeddingService
    from backend.services.vector_store.chroma_store import ChromaVectorStore
    
    container.register("embedding_service", UnifiedEmbeddingService, singleton=True)
    container.register(
        "vector_store", 
        ChromaVectorStore, 
        singleton=True, 
        dependencies={"chroma_client", "embedding_service"}
    )


def register_ai_services(container: ServiceContainer) -> None:
    """Register AI/ML prediction services."""
    from backend.services.timegpt_service import TimeGPTService
    from backend.services.search_service import SemanticSearchService
    
    container.register("timegpt_service", TimeGPTService, singleton=True)
    container.register(
        "search_service",
        lambda: SemanticSearchService(
            vector_store=container.get("vector_store"),
            embedding_service=container.get("embedding_service")
        ),
        singleton=True,
        dependencies={"vector_store", "embedding_service"}
    )


def register_optimization_services(container: ServiceContainer) -> None:
    """Register optimization and testing services."""
    from backend.services.auto_optimizer import AutoOptimizer
    from backend.services.prompt_optimizer import PromptABTest
    
    # NON-SINGLETON: fresh instance per call for testability
    container.register(
        "auto_optimizer", 
        AutoOptimizer, 
        singleton=False,
        dependencies={"redis_client", "prompt_optimizer"}
    )
    container.register(
        "prompt_optimizer", 
        PromptABTest, 
        singleton=True,
        dependencies={"redis_client"}
    )


def register_all_services(container: ServiceContainer | None = None) -> ServiceContainer:
    """Register all services to container.
    
    Args:
        container: Target container (defaults to global)
    
    Returns:
        Container with all services registered
    """
    if container is None:
        container = get_container()
    
    register_core_services(container)
    register_vector_services(container)
    register_ai_services(container)
    register_optimization_services(container)
    
    # Validate dependency graph
    warnings = container.verify_all_dependencies()
    if warnings:
        import warnings as warn_module
        for w in warnings:
            warn_module.warn(f"DI Registry: {w}")
    
    return container
