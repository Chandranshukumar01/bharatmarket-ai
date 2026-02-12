# Product Requirement Document (PRD): BharatMarket AI

## 👥 User Personas
1. **The Traditional Retailer**: Owns a jewelry shop in Jaipur. Tech-aware but busy. Needs quick, reliable campaigns for Dhanteras.
2. **The Modern Boutique Owner**: Sells textiles in Surat. Uses WhatsApp for 80% of sales. Needs to know which customers are at risk of leaving.
3. **The Growth Consultant**: Helps 10+ local businesses. Needs a data-driven way to prove ROI to his clients.

## 📖 User Stories
- *As a shop owner*, I want to generate a Navratri campaign in Gujarati that sounds like a local, so I can build trust with my community.
- *As a business owner*, I want to know which 5% of my customers drive 50% of my revenue, so I can give them early access to sales.
- *As a manager*, I want to see the exact revenue impact of my last WhatsApp blast, so I can justify my marketing budget.

## ✨ Core Features
| Feature | Priority | Status | Description |
|:---|:---:|:---:|:---|
| Multilingual Gen | P0 | ✅ | Support for 9 languages with cultural safety checks. |
| Customer Clusters | P0 | ✅ | K-Means clustering for automated segmentation. |
| Graph Attribution | P1 | ✅ | Neo4j-based tracking of the customer journey. |
| Revenue Simulator | P1 | ✅ | Interactive sandbox for testing marketing strategies. |
| Budget Manager | P1 | ✅ | Real-time monitoring of free-tier resource limits. |

## 📊 Success Metrics (KPIs)
- **Primary**: Conversion Rate Uplift (Target: +15%).
- **Secondary**: Model Confidence Score (Target: >80%).
- **Operational**: API Latency (Target: <200ms for core services).

## ⚠️ Constraints
- **Infrastructure**: Must run on $0 monthly cost (Vercel + Render + Supabase free tiers).
- **Rate Limits**: Must handle Gemini 60 req/min limit through aggressive caching.
