# ADR 001: K-Means Clustering for Customer Segmentation

## Context
BharatMarket AI needs to segment customers into actionable groups (Champions, At Risk, etc.) to optimize marketing ROI. Rule-based segmentation (if-else) is rigid and doesn't scale well as data complexity increases.

## Decision
We implemented K-means clustering (via `SegmentationService`) using RFM (Recency, Frequency, Monetary) data.

## Rationale
- **Discovery**: Unlike rule-based systems, clustering can discover hidden patterns in customer behavior specific to Tier 2/3 Indian markets.
- **Scalability**: K-means is computationally efficient, allowing real-time segmentation of 10k+ customers on free-tier CPU limits.
- **Interpretability**: By mapping centroids back to RFM labels, we provide human-readable segment names that SMEs understand.

## Consequences
- Requires periodic recalculation (lazy evaluation implemented to save resources).
- Standardizes marketing strategy across similar customer profiles.
