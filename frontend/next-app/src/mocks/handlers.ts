import { http, HttpResponse } from 'msw';

// Mock campaign generation responses
export const handlers = [
  // Health check endpoint
  http.get('*/health', () => {
    return HttpResponse.json({ status: 'healthy', service: 'bharatmarket-api' });
  }),

  // Campaign generation stream endpoint
  http.post('*/api/v1/campaigns/generate/stream', async () => {
    // Simulate streaming response with multiple chunks
    const encoder = new TextEncoder();
    const stream = new ReadableStream({
      async start(controller) {
        const campaigns = [
          {
            language: 'english',
            content: '🪔 Diwali Dhamaka Offer! Get 30% off on all jewelry. Limited time only!',
            headline: 'Diwali Dhamaka - 30% Off',
            call_to_action: 'Shop Now',
            estimated_reach: 12500,
            confidence_score: 0.92
          },
          {
            language: 'hindi',
            content: '🪔 दीवाली धमाका ऑफर! सभी गहनों पर 30% की छूट। समय सीमित!',
            headline: 'दीवाली धमाका - 30% छूट',
            call_to_action: 'अभी खरीदें',
            estimated_reach: 28700,
            confidence_score: 0.89
          },
          {
            language: 'gujarati',
            content: '🪔 દિવાળી ધમાકા ઓફર! બધા ગહનાઓ પર 30% ડિસ્કાઉન્ટ',
            headline: 'દિવાળી ધમાકા - 30% ડિસ્કાઉન્ટ',
            call_to_action: 'હવે ખરીદો',
            estimated_reach: 15400,
            confidence_score: 0.87
          }
        ];

        for (const campaign of campaigns) {
          const data = `data: ${JSON.stringify(campaign)}\n\n`;
          controller.enqueue(encoder.encode(data));
          // Small delay between chunks
          await new Promise(resolve => setTimeout(resolve, 500));
        }

        controller.enqueue(encoder.encode('data: [DONE]\n\n'));
        controller.close();
      }
    });

    return new HttpResponse(stream, {
      headers: {
        'Content-Type': 'text/event-stream',
        'Cache-Control': 'no-cache',
        'Connection': 'keep-alive',
      },
    });
  }),

  // Regular campaign generation endpoint
  http.post('*/api/v1/campaigns/generate', async () => {
    return HttpResponse.json({
      success: true,
      data: {
        id: crypto.randomUUID(),
        campaigns: [
          {
            language: 'english',
            content: 'Diwali Special Offer!',
            roi_prediction: 2.4
          }
        ]
      }
    });
  }),

  // List campaigns
  http.get('*/api/v1/campaigns', () => {
    return HttpResponse.json({
      campaigns: [
        {
          id: '1',
          city: 'Mumbai',
          festival: 'Diwali',
          business_type: 'Jewelry',
          budget: 5000,
          status: 'completed',
          created_at: new Date().toISOString()
        },
        {
          id: '2',
          city: 'Jaipur',
          festival: 'Navratri',
          business_type: 'Textiles',
          budget: 8000,
          status: 'completed',
          created_at: new Date(Date.now() - 86400000).toISOString()
        }
      ]
    });
  }),

  // Analytics endpoints
  http.get('*/api/v1/analytics/overview', () => {
    return HttpResponse.json({
      total_campaigns: 12,
      total_reach: 125000,
      avg_roi: 2.4,
      conversion_rate: 0.18
    });
  }),

  http.get('*/api/v1/analytics/insights', () => {
    return HttpResponse.json({
      insights: [
        {
          id: '1',
          type: 'performance',
          title: 'Regional Language Campaigns Perform Better',
          description: 'Campaigns in Hindi and Gujarati show 35% higher engagement',
          severity: 'medium',
          confidence: 0.92
        }
      ]
    });
  })
];
