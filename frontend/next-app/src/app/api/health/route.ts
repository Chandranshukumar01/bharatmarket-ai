import { NextResponse } from 'next/server';

/**
 * Health check endpoint for Next.js frontend.
 * Used by Kubernetes / Docker to verify the frontend is responding.
 */
export async function GET() {
  return NextResponse.json(
    {
      status: 'ok',
      timestamp: new Date().toISOString(),
      service: 'bharatmarket-frontend',
      version: '0.1.0'
    },
    {
      status: 200,
    }
  );
}
