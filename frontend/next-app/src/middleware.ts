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
    // Skip Next.js internals
    '/((?!_next/).*)',
    // Explicitly include manifest and service worker
    '/manifest.json',
    '/sw.js',
    // Run on API routes
    '/(api|trpc)(.*)',
  ],
};
