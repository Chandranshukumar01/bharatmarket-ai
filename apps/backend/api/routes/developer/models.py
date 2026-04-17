from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class SDKDownloadRequest(BaseModel):
    """Request to generate an SDK."""

    language: str = Field(
        ..., description="Programming language (python, javascript, php, go)"
    )
    version: str = Field(default="latest", description="SDK version")
    api_key: Optional[str] = Field(None, description="API key to embed in SDK")


class SDKInfo(BaseModel):
    """SDK information response."""

    language: str
    version: str
    code: str
    installation: str
    documentation_url: str
    examples: List[Dict[str, str]]


class APIEndpointInfo(BaseModel):
    """API endpoint information."""

    path: str
    method: str
    summary: str
    description: str
    parameters: List[Dict[str, Any]]
    request_example: Optional[Dict[str, Any]]
    response_example: Optional[Dict[str, Any]]
    try_it_url: str


class PlaygroundSession(BaseModel):
    """Interactive playground session."""

    session_id: str
    api_key: Optional[str]
    base_url: str = "https://api.bharatmarket.ai"
    endpoints: List[APIEndpointInfo]


class CodeExample(BaseModel):
    """Code example for a specific use case."""

    title: str
    description: str
    language: str
    code: str
    output_preview: Optional[str]
