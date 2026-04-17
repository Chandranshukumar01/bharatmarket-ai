"""
Service Registry for bharatmarket-ai

Centralizes all service registrations with explicit dependencies.
Replaces scattered @lru_cache and global singletons.
"""

from __future__ import annotations

from backend.di.container import ServiceContainer, get_container


def register_core_services(container: ServiceContainer) -> None:
    """Register infrastructure services (Redis, DB clients)."""
    from backend.core.clients import get_redis_client, get_chroma_client, get_neo4j_driver
    
    container.register("redis_client", get_redis_client, singleton=True)
    container.register("chroma_client", get_chroma_client, singleton=True)
    container.register("neo4j_driver", get_neo4j_driver, singleton=True)


def register_vector_services(container: ServiceContainer) -> None:
    """Register vector store and embedding services."""
    from backend.domain.ai.vector_store.embeddings import UnifiedEmbeddingService
    from backend.domain.ai.vector_store.chroma_store import ChromaVectorStore
    
    container.register("embedding_service", UnifiedEmbeddingService, singleton=True)
    container.register(
        "vector_store", 
        ChromaVectorStore, 
        singleton=True, 
        dependencies={"chroma_client", "embedding_service"}
    )


def register_ai_services(container: ServiceContainer) -> None:
    """Register AI/ML prediction services."""
    from backend.domain.prediction.timegpt import TimeGPTService
    from backend.domain.ai.search import SemanticSearchService
    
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
    from backend.domain.campaign.optimizer import AutoOptimizer
    from backend.domain.ai.prompt_optimizer import PromptABTest
    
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


def register_security_services(container: ServiceContainer) -> None:
    """Register 2026 Zero-Trust security stack.
    
    CRITICAL FIX: These services were missing, causing ServiceNotFoundError
    in test_intelligence_engine.py and production runtime failures.
    """
    from backend.domain.privacy.semantic_firewall import SemanticFirewall
    from backend.domain.privacy.adversarial_shield import AdversarialShield
    from backend.domain.common.shadow_manager import ShadowManager
    from backend.domain.campaign.quality_judge import QualityJudge
    from backend.core.common.chaos_controller import ChaosController
    
    # Register with singleton scope (stateful services)
    container.register("semantic_firewall", SemanticFirewall, singleton=True)
    container.register("adversarial_shield", AdversarialShield, singleton=True)
    container.register("shadow_manager", lambda: ShadowManager(), singleton=True)
    container.register("quality_judge", QualityJudge, singleton=True)
    container.register("chaos_controller", ChaosController, singleton=True)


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
    register_security_services(container)
    
    # Validate dependency graph
    warnings = container.verify_all_dependencies()
    if warnings:
        import warnings as warn_module
        for w in warnings:
            warn_module.warn(f"DI Registry: {w}")
    
    return container
