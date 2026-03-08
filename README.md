# BharatMarket AI 🇮🇳

> **Work in Progress: Fixing Foundation & Core Dependencies**

**Status:** Under Construction. The original claims of this repository were heavily inflated for a portfolio. I am currently rewriting the core so that it *actually* boots and functions correctly.

This project aims to be an AI-Powered Marketing Intelligence tool for Indian Local Businesses. 

---

## 🛠️ Current Action Plan

1. **Stop the Bleeding**: Fixing broken Pydantic / LangChain component imports to get the FastAPI server to successfully boot without `ModuleNotFoundError`.
2. **Clean Up**: Removed chaotic local test logs, DB dumps, and inaccurate reports that were tracked in Git.
3. **Honest Rebuild**: Establish exactly **ONE** functional endpoint from end-to-end, fully tested and working, before adding anything else. 

## ⚠️ Known Issues
- Test coverage is currently ~12% with broken core paths.
- Claimed P99 latency and live endpoints are offline or timing out due to backend crashes.
- Unawaited coroutines exist in caching logic that will be removed or refactored.

---

## 🚀 Future Quick Start (Once Fixed)

Currently, the `docker-compose` and local run scripts are non-functional due to the dependency mismatches. Once resolved, the standard boot sequence will be restored:

```bash
# Clone it
git clone https://github.com/Chandranshukumar01/bharatmarket-ai.git
cd bharatmarket-ai

# Set up env
cp .env.example .env

# Run it
docker-compose up --build -d
```

## License

MIT
