"""BharatMarket AI - Backend Package
Production-grade hyperlocal marketing intelligence engine for Indian SMEs.
"""

import sys
from unittest.mock import MagicMock

sys.modules["langgraph_checkpoint_postgres"] = MagicMock()
sys.modules["langgraph.checkpoint.postgres"] = MagicMock()

__version__ = "0.1.0"
__author__ = "Chandranshu Kumar"
