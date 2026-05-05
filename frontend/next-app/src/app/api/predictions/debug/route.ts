/**
 * Phase I: Cache Diagnostic Endpoint
 *
 * Returns the truth about what exists where for any given key.
 * Use to detect memory/CDN/shard drift and normalization bugs.
 *
 * Usage: GET /api/predictions/debug?city=mumbai&festival=diwali&business_type=jewelry
 */

import { NextRequest, NextResponse } from 'next/server';
import { promises as fs } from 'fs';
import path from 'path';

// Import the SAME normalization functions from the main route
// (duplicated here to avoid circular — but MUST stay in sync)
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

export async function GET(request: NextRequest) {
    // Gate: only in non-production
    if (process.env.NODE_ENV === 'production' && !process.env.ENABLE_DEBUG_ENDPOINTS) {
        return NextResponse.json({ error: 'Not available in production' }, { status: 404 });
    }

    const { searchParams } = new URL(request.url);
    const city = searchParams.get('city');
    const festival = searchParams.get('festival');
    const businessType = searchParams.get('business_type');

    if (!city || !festival || !businessType) {
        return NextResponse.json({
            error: 'Required params: city, festival, business_type',
            example: '/api/predictions/debug?city=mumbai&festival=diwali&business_type=jewelry',
        }, { status: 400 });
    }

    const shardName = cityToShardName(city);
    const lookupKey = buildLookupKey(festival, businessType);

    // Check 1: Does the shard file exist?
    const shardPath = path.join(process.cwd(), 'public', 'data', 'predictions', `${shardName}.json`);
    let shardExists = false;
    let keyExistsInShard = false;
    let shardEntryCount = 0;
    let sampleKeys: string[] = [];

    try {
        const raw = await fs.readFile(shardPath, 'utf-8');
        const data = JSON.parse(raw);
        shardExists = true;
        shardEntryCount = Object.keys(data).length;
        keyExistsInShard = lookupKey in data;
        sampleKeys = Object.keys(data).slice(0, 5);
    } catch {
        // shard doesn't exist
    }

    // Check 2: Read manifest
    let manifestVersion = 'unknown';
    let manifestGenerated = 'unknown';
    try {
        const manifestPath = path.join(process.cwd(), 'public', 'data', 'predictions', '_manifest.json');
        const manifestRaw = await fs.readFile(manifestPath, 'utf-8');
        const manifest = JSON.parse(manifestRaw);
        manifestVersion = manifest.version || 'v1';
        manifestGenerated = manifest.generated_at || 'unknown';
    } catch {
        // no manifest
    }

    const result = {
        query: { city, festival, business_type: businessType },
        normalization: {
            shard_name: shardName,
            lookup_key: lookupKey,
            festival_normalized: normalizeFestival(festival),
            business_type_normalized: normalizeKey(businessType),
        },
        shard: {
            exists: shardExists,
            path: `public/data/predictions/${shardName}.json`,
            entry_count: shardEntryCount,
            key_found: keyExistsInShard,
            sample_keys: sampleKeys,
        },
        dataset: {
            version: manifestVersion,
            generated_at: manifestGenerated,
        },
        verdict: keyExistsInShard
            ? '✅ Key exists — edge will serve this instantly'
            : shardExists
                ? '⚠️ Shard exists but key NOT found — normalization mismatch or missing combo'
                : '❌ Shard missing — city not precomputed, will fallback to backend',
    };

    return NextResponse.json(result, {
        headers: { 'Cache-Control': 'no-store' },
    });
}
