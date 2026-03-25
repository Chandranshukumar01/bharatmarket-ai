"""Fake LLM implementations for unit testing.

Never hit real LLM APIs in unit tests - use these fakes instead.

Uses: @deep-thinker, @api-integration-specialist, @hallucination-validator, @test-runner-validator
"""
from typing import Dict, List, Any, Optional, AsyncGenerator
from dataclasses import asdict
from tests.factories import CampaignResult, ContentBlock


class FakeLLM:
    """Deterministic fake LLM for unit tests.
    
    Returns structured, predictable responses based on input context.
    Never makes real API calls.
    """
    
    def __init__(self, seed: int = 42):
        self.seed = seed
        self.call_count = 0
        self.last_prompt = None
    
    def generate(self, prompt: str, **kwargs) -> Dict[str, Any]:
        """Generate deterministic campaign content."""
        self.call_count += 1
        self.last_prompt = prompt
        
        # Extract context from prompt or kwargs
        city = kwargs.get("city", "mumbai")
        festival = kwargs.get("festival", "diwali")
        business_type = kwargs.get("business_type", "jewelry")
        language = kwargs.get("language", "hindi")
        
        # Return deterministic result based on inputs
        result = CampaignResult(
            headlines=[
                f"Celebrate {festival.title()} with {business_type.title()}",
                f"{festival.title()} Special Offers on {business_type.title()}",
            ],
            ad_copy=f"This {festival}, discover our exclusive {business_type} collection in {city}. "
                    f"Crafted with tradition, designed for you.",
            call_to_action=f"Visit our {city} store today!",
            cultural_elements=[
                f"{festival}_traditions",
                f"{city}_culture",
                "family_celebration"
            ],
            target_audience=f"families in {city} celebrating {festival}",
            key_messaging=f"{festival} joy with {business_type}",
            expected_roi=2.5,
            cultural_score=0.92
        )
        
        return result.to_dict()
    
    async def agenerate(self, prompt: str, **kwargs) -> Dict[str, Any]:
        """Async version of generate."""
        return self.generate(prompt, **kwargs)
    
    def generate_stream(self, prompt: str, **kwargs) -> AsyncGenerator[str, None]:
        """Stream fake LLM tokens."""
        # Simulate streaming by yielding chunks
        chunks = ["Mock ", "campaign ", "generation ", "in ", "progress..."]
        for chunk in chunks:
            yield chunk
    
    def get_stats(self) -> Dict[str, Any]:
        """Get call statistics for test verification."""
        return {
            "call_count": self.call_count,
            "last_prompt": self.last_prompt,
            "seed": self.seed
        }


class FakeMultiModalLLM:
    """Fake LLM that supports multiple output formats.
    
    Returns different content types based on output_formats parameter.
    """
    
    def __init__(self):
        self.supported_formats = ["text", "voice", "video", "social", "email"]
    
    async def generate(
        self,
        context: Dict[str, Any],
        output_formats: List[str] = None
    ) -> Dict[str, ContentBlock]:
        """Generate content in multiple formats."""
        if output_formats is None:
            output_formats = ["text"]
        
        city = context.get("city", "mumbai")
        festival = context.get("festival", "diwali")
        
        results = {}
        
        for fmt in output_formats:
            if fmt == "text":
                results[fmt] = ContentBlock(
                    text=f"Mock {festival} campaign for {city}",
                    whatsapp=f"WhatsApp: {festival} offers!",
                    sms=f"SMS: {festival} deals!"
                )
            elif fmt == "voice":
                results[fmt] = ContentBlock(
                    voice_script=f"Welcome to our {festival} celebration in {city}..."
                )
            elif fmt == "video":
                results[fmt] = ContentBlock(
                    text=f"Video storyboard for {festival} campaign"
                )
            elif fmt == "social":
                results[fmt] = ContentBlock(
                    social_caption=f"Celebrate {festival} with us! #{festival} #{city}"
                )
            elif fmt == "email":
                results[fmt] = ContentBlock(
                    email_subject=f"Special {festival.title()} Offers in {city.title()}",
                    email_body=f"Dear customer, celebrate {festival} with our exclusive offers..."
                )
            else:
                results[fmt] = ContentBlock(text=f"Mock {fmt} content")
        
        return {k: asdict(v) for k, v in results.items()}


class FakeGeminiProvider:
    """Fake Google Gemini provider for testing."""
    
    def __init__(self, api_key: str = "fake-key"):
        self.api_key = api_key
        self.available = True
    
    def is_available(self) -> bool:
        return self.available
    
    def embed_query(self, text: str) -> List[float]:
        """Generate fake embedding vector."""
        # Deterministic embedding based on text hash
        import hashlib
        hash_val = int(hashlib.md5(text.encode()).hexdigest(), 16)
        return [(hash_val % 100) / 100.0 for _ in range(768)]
    
    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """Generate fake embeddings for multiple documents."""
        return [self.embed_query(t) for t in texts]
    
    async def generate_content(
        self,
        prompt: str,
        temperature: float = 0.7,
        max_tokens: int = 1000
    ) -> str:
        """Generate fake content."""
        return f"Generated content for: {prompt[:50]}..."


class FakeChromaStore:
    """Fake ChromaDB vector store for testing."""
    
    def __init__(self):
        self.documents = []
        self.available = True
    
    def is_available(self) -> bool:
        return self.available
    
    def query(
        self,
        query_embedding: List[float],
        n_results: int = 10,
        filters: Dict[str, Any] = None
    ) -> List[Dict[str, Any]]:
        """Return fake search results."""
        from tests.factories import make_search_results
        return make_search_results(count=min(n_results, 5))
    
    def add_documents(self, documents: List[Dict[str, Any]]) -> int:
        """Add documents to fake store."""
        self.documents.extend(documents)
        return len(documents)
    
    def collection_count(self) -> int:
        return len(self.documents)


class FakeNeo4jDriver:
    """Fake Neo4j driver for testing."""
    
    def __init__(self):
        self.connected = True
    
    def session(self):
        return FakeNeo4jSession()
    
    def verify_connectivity(self):
        if not self.connected:
            raise Exception("Not connected")


class FakeNeo4jSession:
    """Fake Neo4j session for testing."""
    
    def run(self, query: str, **parameters) -> "FakeNeo4jResult":
        """Execute fake query."""
        return FakeNeo4jResult(parameters)
    
    def __enter__(self):
        return self
    
    def __exit__(self, *args):
        pass


class FakeNeo4jResult:
    """Fake Neo4j result for testing."""
    
    def __init__(self, parameters: Dict[str, Any]):
        self.parameters = parameters
    
    def single(self):
        """Return fake result."""
        from tests.factories import GraphContext
        return GraphContext(
            city=self.parameters.get("city", "mumbai"),
            festival=self.parameters.get("festival", "diwali")
        ).to_dict()


# Convenience fixtures for conftest.py
def make_fake_llm():
    """Factory function for FakeLLM."""
    return FakeLLM()


def make_fake_gemini():
    """Factory function for FakeGeminiProvider."""
    return FakeGeminiProvider()


def make_fake_chroma():
    """Factory function for FakeChromaStore."""
    return FakeChromaStore()


def make_fake_neo4j():
    """Factory function for FakeNeo4jDriver."""
    return FakeNeo4jDriver()
