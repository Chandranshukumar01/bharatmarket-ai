# Technical Architecture Document

## 🏗️ System Overview
BharatMarket AI is built on a 7-service micro-architecture designed for maximum resource efficiency on free-tier infrastructure.

### 1. Agentic AI Stack (LangGraph)
We use a stateful multi-agent system to handle the complex task of cultural localization.
- **Festival Analyzer**: Queries the festival commercial database.
- **Cultural Adapter**: Injects regional nuances (e.g., "Mawari" tone for Jaipur).
- **Campaign Generator**: Invokes Gemini/OpenAI with structured output.
- **Validator**: Scores the draft against safety and compliance rules.

### 2. Machine Learning Engine (K-Means)
Instead of simple if-else logic, we use **K-Means Clustering** with silhouette optimization.
- **Input**: RFM (Recency, Frequency, Monetary) data.
- **Output**: 9 strategic segments (Champions, Hibernating, etc.).
- **Benefit**: Discovers non-obvious clusters that traditional rule-based systems miss.

### 3. Graph Intelligence (Neo4j)
To solve the **Attribution Problem**, we model the marketing funnel as a graph.
- **Nodes**: Customers, Campaigns, Purchases.
- **Edges**: `SAW`, `CLICKED`, `MADE`.
- **Logic**: Multi-touch attribution (Linear, Time-decay) is calculated via Cypher queries, which are 10x faster than recursive SQL joins for this use case.

## 💾 Data Strategy
- **Primary DB**: PostgreSQL (Supabase) for structured business and customer data.
- **Vector Store**: ChromaDB (simulated/local) for campaign example similarity search.
- **Cache Layer**: Redis for real-time analytics and budget tracking.

## 🛡️ Security & Performance
- **Auth**: Clerk JWT integration with async JWKS fetching.
- **Concurrency**: `asyncio.TaskGroup` for parallel language generation.
- **Resilience**: Centralized `BudgetManager` with "Transparent UI" fallback logic to handle external API rate limits.

## 📈 Scalability Plan
- **Horizontal**: Stateless FastAPI containers scale easily.
- **Data**: Sharding by `business_id` if storage exceeds free limits.
- **Intelligence**: Fine-tuned LLM adapters for specific Indian retail verticals.
