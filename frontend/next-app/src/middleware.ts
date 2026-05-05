import { clerkMiddleware, createRouteMatcher } from "@clerk/nextjs/server";

// Define public routes (like history/analytics views if we want them public)
const isPublicRoute = createRouteMatcher([
  '/sign-in(.*)',
  '/sign-up(.*)',
  '/public(.*)', // Adjust as needed
  '/',
  '/manifest.json',
  '/sw.js',
  '/icons/(.*)',
  '/api/predictions/(.*)',  // Edge prediction routes — serve static precomputed data
  '/api/health(.*)',        // Health check endpoint
  '/api/vitals(.*)',        // Web vitals endpoint
]);

export default clerkMiddleware(async (auth, request) => {
  if (!isPublicRoute(request)) {
    // Redirect unauthenticated users to sign-in instead of returning 404
    await auth.protect({
      unauthenticatedUrl: new URL('/sign-in', request.url).toString(),
    });
  }
});

export const config = {
  matcher: [
    // Skip all static files, Next.js internals
    '/((?!_next|.*\\.).*)',
    // Run on API routes  
    '/(api|trpc)(.*)',
  ],
};
