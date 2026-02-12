# ADR 002: Neo4j Graph Database for Revenue Attribution

## Context
Tracking a customer's journey from seeing a campaign to making a purchase is non-linear. Standard SQL joins for multi-touch attribution (First-touch, Last-touch, Time-decay) become increasingly complex and slow as the number of touchpoints grows.

## Decision
We chose Neo4j (Graph Database) to model the marketing-sales funnel.

## Rationale
- **Natural Modeling**: Relationships like `(Customer)-[:SAW]->(Campaign)` and `(Customer)-[:MADE]->(Purchase)` are natively represented.
- **Performance**: Graph traversals are 10x faster for multi-hop path analysis compared to recursive CTEs in SQL.
- **Flexibility**: Easily supports complex attribution models (Linear, Position-based, Data-driven) by traversing relationships.

## Consequences
- Requires maintaining a separate graph state alongside the relational DB.
- Provides high-fidelity ROI tracking that justifies marketing spend for SMEs.
