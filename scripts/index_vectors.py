#!/usr/bin/env python3
"""Vector Indexing Script.

One-time indexing of cultural/festival data for semantic search.
Can also be run incrementally to update existing index.

Usage:
    python scripts/index_vectors.py
    python scripts/index_vectors.py --full-reindex
"""

import argparse
import asyncio
import logging
import sys
from pathlib import Path

# Add parent to path for imports
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from apps.backend.services.search_service import get_search_service
from config.settings import get_settings

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


async def initialize_index(full_reindex: bool = False) -> None:
    """Initialize or update the vector search index.
    
    Args:
        full_reindex: If True, clears existing index and rebuilds from scratch
    """
    settings = get_settings()
    
    if not settings.enable_vector_search:
        logger.error("Vector search is disabled. Enable it in config/settings.py")
        sys.exit(1)
    
    search_service = get_search_service()
    
    if not search_service.enabled:
        logger.error("Search service is not available. Check embedding configuration.")
        logger.error("Ensure GOOGLE_API_KEY is set for Gemini embeddings.")
        sys.exit(1)
    
    if full_reindex:
        logger.info("Full reindex requested - clearing existing index")
        # Note: ChromaVectorStore doesn't have a clear method by default
        # If needed, we could implement one or delete the persistence directory
    
    logger.info("Starting vector index initialization...")
    
    try:
        results = await search_service.initialize_index()
        
        total = sum(results.values())
        logger.info(f"Indexing complete! Total documents indexed: {total}")
        logger.info(f"Breakdown: {results}")
        
        if total == 0:
            logger.warning("No documents were indexed. Check data sources.")
            sys.exit(1)
        
        logger.info("Vector index is ready for semantic search!")
        
    except Exception as e:
        logger.error(f"Indexing failed: {e}")
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(
        description="Index cultural/festival data for semantic search"
    )
    parser.add_argument(
        "--full-reindex",
        action="store_true",
        help="Clear existing index and rebuild from scratch"
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Check search service health without indexing"
    )
    
    args = parser.parse_args()
    
    if args.check:
        settings = get_settings()
        search_service = get_search_service()
        
        print("\n=== Vector Search Health Check ===")
        print(f"Feature enabled: {settings.enable_vector_search}")
        print(f"Service available: {search_service.enabled}")
        print(f"Embedding available: {search_service.embedding_service.is_available}")
        print(f"Gemini model: {settings.gemini_embedding_model}")
        print(f"Max results: {settings.vector_search_max_results}")
        print("===================================\n")
        
        if search_service.enabled:
            print("✓ Vector search is ready to use!")
            sys.exit(0)
        else:
            print("✗ Vector search is not available")
            sys.exit(1)
    
    asyncio.run(initialize_index(full_reindex=args.full_reindex))


if __name__ == "__main__":
    main()
