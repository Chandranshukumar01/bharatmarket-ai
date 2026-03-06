# Fix Remaining Production Issues

## Summary
Fix Clerk middleware 401 errors on static assets, resolve backend 500 error on evaluation/predict endpoint, and eliminate chart rendering warnings.

## Issue 1: Clerk Middleware Blocking Static Assets (401 errors)
**Root Cause Analysis:**
- The middleware.ts config uses a complex regex matcher that excludes `.json` files
- However, the matcher config at lines 23-30 has a conflicting pattern
- The `isPublicRoute` correctly includes `/manifest.json` and `/sw.js`, but the matcher config may be bypassing middleware entirely for these files OR Clerk's default auth is intercepting them

**Solution:**
1. Update middleware matcher to explicitly handle static assets
2. Ensure public routes are properly excluded from auth protection

## Issue 2: Backend 500 Error on /evaluation/predict
**Root Cause Analysis:**
- The `predict_campaign_performance` method in intelligence_engine.py (line 171-223) may fail if database is unavailable
- Line 181: `await self.get_historical_benchmark()` could throw exception if session is None
- No try-catch block in the evaluation route handler

**Solution:**
1. Add error handling in the predict endpoint
2. Return fallback predictions when database is unavailable

## Issue 3: Chart Rendering Warnings
**Root Cause Analysis:**
- Recharts components get width/height of -1 when container has no explicit dimensions
- Common issue with ResponsiveContainer when parent has no defined size

**Solution:**
1. Add explicit min-height to chart containers
2. Ensure parent containers have defined dimensions

## Implementation Order:
1. Fix Clerk middleware matcher config
2. Add error handling to evaluation/predict endpoint
3. Fix chart container dimensions
