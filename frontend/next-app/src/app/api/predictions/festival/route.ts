/**
 * Phase G+H: Edge-First Prediction API Route (Hardened)
 *
 * Architecture:
 *   1. Hot shard preload for top cities (cold-start mitigation)
 *   2. Static JSON shard lookup with O(1) key match
 *   3. Backend fallback for unknown combos only
 */

import { NextRequest, NextResponse } from 'next/server';
import { promises as fs } from 'fs';
import path from 'path';

// ============================================================================
// Dataset versioning — bump this when recomputing shards
// ============================================================================
const DATASET_VERSION = 'v1';
const DATA_DIR = path.join(process.cwd(), 'public', 'data', 'predictions');

interface PredictionResponse {
    prediction?: {
        expected_revenue?: {
            normal_period: number;
            festival_period: number;
        };
    };
    [key: string]: unknown;
}

interface RequestBody {
    city: string;
    festival: string;
    business_type: string;
    historical_avg_daily_sales?: number;
}

// ============================================================================
// Key normalization — SINGLE SOURCE OF TRUTH
// ============================================================================

function normalizeKey(value: string): string {
    return (value || '').trim().toLowerCase();
}

function normalizeFestival(festival: string): string {
    let key = normalizeKey(festival);
    key = key.replace(/_\d{4}$/, '');
    return key.replace(/_/g, ' ');
}

function buildLookupKey(festival: string, businessType: string): string {
    return `${normalizeFestival(festival)}:${normalizeKey(businessType)}`;
}

function cityToShardName(city: string): string {
    return normalizeKey(city).replace(/ /g, '_');
}

// ============================================================================
// Shard loading with hot-path preloading
// ============================================================================

const shardCache = new Map<string, Record<string, PredictionResponse>>();
const HOT_CITIES = ['mumbai', 'delhi', 'bangalore', 'hyderabad', 'chennai', 'jaipur', 'pune', 'kolkata'];
let hotShardsLoaded = false;

async function loadShard(cityKey: string): Promise<Record<string, PredictionResponse> | null> {
    const shardName = cityToShardName(cityKey);

    if (shardCache.has(shardName)) {
        return shardCache.get(shardName)!;
    }

    try {
        const shardPath = path.join(DATA_DIR, `${shardName}.json`);
        const raw = await fs.readFile(shardPath, 'utf-8');
        const data = JSON.parse(raw);
        shardCache.set(shardName, data);
        return data;
    } catch {
        return null;
    }
}

async function preloadHotShards(): Promise<void> {
    if (hotShardsLoaded) return;
    hotShardsLoaded = true;

    const results = await Promise.allSettled(
        HOT_CITIES.map(city => loadShard(city))
    );

    const loaded = results.filter(r => r.status === 'fulfilled' && r.value !== null).length;
    console.log(`[EDGE] Preloaded ${loaded}/${HOT_CITIES.length} hot shards`);
}

// ============================================================================
// Response helpers
// ============================================================================

const BASELINE_SALES = 50000.0;

function makeCacheHeaders(layer: string): Record<string, string> {
    return {
        'Cache-Control': 'public, max-age=300, s-maxage=3600, stale-while-revalidate=86400',
        'Content-Type': 'application/json',
        'X-Cache-Layer': layer,
        'X-Dataset-Version': DATASET_VERSION,
    };
}

// ============================================================================
// POST handler
// ============================================================================

export async function POST(request: NextRequest) {
    const start = Date.now();

    // Trigger hot shard preload
    void preloadHotShards();

    let body: RequestBody;
    try {
        body = await request.json();
    } catch {
        return NextResponse.json(
            { error: 'Invalid JSON body' },
            { status: 400, headers: makeCacheHeaders('error') }
        );
    }

    const { city, festival, business_type, historical_avg_daily_sales } = body;

    if (!city || !festival || !business_type) {
        return NextResponse.json(
            { error: 'Missing required fields: city, festival, business_type' },
            { status: 400, headers: makeCacheHeaders('error') }
        );
    }

    if (city.length > 64 || festival.length > 128 || business_type.length > 64) {
        return NextResponse.json(
            { error: 'Input too long' },
            { status: 400, headers: makeCacheHeaders('error') }
        );
    }

    const shardName = cityToShardName(city);
    const lookupKey = buildLookupKey(festival, business_type);
    const latencyHeader = () => String(Date.now() - start);

    // ── Step 1: Static shard lookup ──
    const shard = await loadShard(city);
    if (shard) {
        const cached = shard[lookupKey];
        if (cached) {
            const userSales = historical_avg_daily_sales || BASELINE_SALES;
            const scale = userSales / BASELINE_SALES;

            const result = {
                ...cached,
                prediction: {
                    ...cached.prediction,
                    expected_revenue: cached.prediction?.expected_revenue
                        ? {
                              normal_period: Math.round(cached.prediction.expected_revenue.normal_period * scale * 100) / 100,
                              festival_period: Math.round(cached.prediction.expected_revenue.festival_period * scale * 100) / 100,
                          }
                        : undefined,
                },
                _source: 'edge_static',
                _version: DATASET_VERSION,
                _latency_ms: Date.now() - start,
            };

            return new NextResponse(JSON.stringify(result), {
                status: 200,
                headers: {
                    ...makeCacheHeaders('edge-hit'),
                    'X-Cache-Shard': shardName,
                    'X-Lookup-Key': lookupKey,
                    'X-Latency-Ms': latencyHeader(),
                },
            });
        }
    }

    // ── Step 2: Backend fallback ──
    const backendUrl = process.env.NEXT_PUBLIC_API_URL || 'https://bharatmarket-ai.onrender.com/api/v1';

    try {
        const backendResponse = await fetch(`${backendUrl}/predictions/festival`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(body),
            signal: AbortSignal.timeout(30000),
        });

        if (!backendResponse.ok) {
            const errorData = await backendResponse.json().catch(() => ({}));
            return NextResponse.json(
                { error: errorData.detail || `Backend error: ${backendResponse.status}` },
                {
                    status: backendResponse.status,
                    headers: {
                        ...makeCacheHeaders('backend-error'),
                        'X-Lookup-Key': lookupKey,
                        'X-Latency-Ms': latencyHeader(),
                    },
                }
            );
        }

        const result = await backendResponse.json();

        return new NextResponse(
            JSON.stringify({
                ...result,
                _source: 'backend_fallback',
                _version: DATASET_VERSION,
                _latency_ms: Date.now() - start,
            }),
            {
                status: 200,
                headers: {
                    ...makeCacheHeaders('backend-fallback'),
                    'X-Cache-Shard': shardName,
                    'X-Lookup-Key': lookupKey,
                    'X-Latency-Ms': latencyHeader(),
                },
            }
        );
    } catch (err: unknown) {
        console.error(`[EDGE] Backend fallback failed for "${lookupKey}":`, err);

        return NextResponse.json(
            {
                error: 'Backend unavailable',
                detail: err instanceof Error ? err.message : 'Unknown error',
                _source: 'edge_error',
                _version: DATASET_VERSION,
                _latency_ms: Date.now() - start,
            },
            {
                status: 503,
                headers: {
                    ...makeCacheHeaders('error'),
                    'X-Lookup-Key': lookupKey,
                    'X-Latency-Ms': latencyHeader(),
                },
            }
        );
    }
}
