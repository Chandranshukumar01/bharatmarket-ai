# Post-Mortem & Reflection

## 🔍 Lessons Learned
1. **Constraint Breeds Creativity**: Designing for a $0 budget forced us to implement aggressive caching and efficient graph queries rather than relying on expensive hardware.
2. **Explainability vs. Accuracy**: In the SME market, business owners trust a system they understand. Simple K-Means clusters with clear names (e.g., "Champions") performed better in user testing than complex black-box embeddings.
3. **Regional Nuance is the Moat**: The "Cultural Safety" layer is our unique differentiator. Global AI models still struggle with Hinglish and specific Indian festival shopping windows.

## 🛠️ Technical Debt Decisions
- **Simulation Mode**: We chose to implement a high-fidelity mock mode for the demo to ensure 100% availability, acknowledging that real production traffic would require a paid Gemini tier.
- **Client-Side Aggregation**: To save Render CPU cycles, some analytics are aggregated on the frontend. While this improves cost, it increases initial bundle size.

## 🚀 Pivot Ideas
- **Fintech Integration**: Use purchase history for credit scoring (SME lending).
- **Supply Chain AI**: Connect campaign predictions to inventory management (e.g., "AI predicts high sales of silver coins, restock now").

## 💡 Future Roadmap
- WhatsApp Business API (Real Integration).
- Multi-tenant dashboard for Marketing Agencies.
- Voice AI for localized radio/store-front ads.
