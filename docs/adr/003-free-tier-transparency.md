# ADR 003: Transparent Free Tier Resource Management

## Context
Running a sophisticated AI platform on $0 infrastructure requires strict adherence to free tier limits (Gemini 60 req/min, Resend 100/day, etc.). Hitting these limits during a demo can lead to "broken" user experiences.

## Decision
Implemented a centralized `BudgetManager` and a "Transparent UI" that shows real-time resource consumption.

## Rationale
- **Trust**: Instead of generic errors, we honestly tell the user why a feature is using a fallback (e.g., "Limit reached, using cached intelligence").
- **Reliability**: Graceful degradation (Real AI → Cached/Rule-based) ensures the platform is 100% available even when quotas are exhausted.
- **Portfolio Strength**: Demonstrates awareness of operational constraints and engineering maturity to hiring managers.

## Consequences
- Requires tracking state (Redis/DB) for API calls.
- Turns a technical limitation into a competitive advantage of "honest, resource-efficient engineering".
