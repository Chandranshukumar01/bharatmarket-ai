import { NextRequest, NextResponse } from 'next/server';

export async function POST(request: NextRequest) {
  try {
    const body = await request.json();
    
    // In an industrial setting, this forwards the metric to an observability
    // platform like Datadog, Sentry, or an OpenTelemetry collector.
    // For this 2026 reference architecture, we log it for backend correlation.
    console.log('[Web Vitals Ingestion]', JSON.stringify({
      metric: body.name,
      value: body.value,
      id: body.id,
      path: body.path,
      timestamp: new Date().toISOString()
    }));
    
    return NextResponse.json({ ok: true, status: 'ingested' }, { status: 200 });
  } catch (error) {
    console.error('[Web Vitals Error] Failed to parse payload', error);
    return NextResponse.json({ error: 'Invalid metrics payload' }, { status: 400 });
  }
}
