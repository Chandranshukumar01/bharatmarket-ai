/**
 * API Contract Layer
 * Shared Zod schemas for frontend, backend, and mocks
 * Ensures type safety and contract validation across the stack
 */

import { z } from 'zod';

// Campaign Generation Request Schema
export const CampaignGenerationRequestSchema = z.object({
  city: z.string().min(2, 'City is required'),
  festival: z.string().min(2, 'Festival is required'),
  business_type: z.string().min(2, 'Business type is required'),
  budget: z.number().positive('Budget must be positive'),
  languages: z.array(z.string()).min(1, 'Select at least one language'),
  tone: z.enum(['balanced', 'traditional', 'modern', 'urgent']),
  optimize_revenue: z.boolean().default(true),
});

export type CampaignGenerationRequest = z.infer<typeof CampaignGenerationRequestSchema>;

// Campaign Result Schema
export const CampaignResultSchema = z.object({
  language: z.string(),
  content: z.string(),
  headline: z.string().optional(),
  call_to_action: z.string().optional(),
  estimated_reach: z.number().optional(),
  confidence_score: z.number().min(0).max(1).optional(),
});

export type CampaignResult = z.infer<typeof CampaignResultSchema>;

// Campaign Schema
export const CampaignSchema = z.object({
  id: z.string().uuid(),
  city: z.string(),
  festival: z.string(),
  business_type: z.string(),
  budget: z.number(),
  languages: z.array(z.string()),
  tone: z.string(),
  optimize_revenue: z.boolean(),
  results: z.array(CampaignResultSchema),
  status: z.enum(['generating', 'completed', 'failed']),
  created_at: z.string().datetime(),
  updated_at: z.string().datetime(),
  error: z.string().optional(),
});

export type Campaign = z.infer<typeof CampaignSchema>;

// Analytics Overview Schema
export const AnalyticsOverviewSchema = z.object({
  total_campaigns: z.number().int().nonnegative(),
  total_reach: z.number().int().nonnegative(),
  avg_roi: z.number().nonnegative(),
  conversion_rate: z.number().min(0).max(1),
});

export type AnalyticsOverview = z.infer<typeof AnalyticsOverviewSchema>;

// API Response wrapper helper
export function createApiSuccessResponseSchema<T extends z.ZodTypeAny>(dataSchema: T) {
  return z.object({
    success: z.literal(true),
    data: dataSchema,
    timestamp: z.string().datetime().optional(),
  });
}

export const ApiErrorResponseSchema = z.object({
  success: z.literal(false),
  error: z.object({
    code: z.string(),
    message: z.string(),
    details: z.record(z.string(), z.unknown()).optional(),
  }),
  timestamp: z.string().datetime().optional(),
});

// Validation helpers
export function validateCampaignRequest(data: unknown): CampaignGenerationRequest {
  return CampaignGenerationRequestSchema.parse(data);
}

export function validateCampaignResult(data: unknown): CampaignResult {
  return CampaignResultSchema.parse(data);
}

export function validateCampaign(data: unknown): Campaign {
  return CampaignSchema.parse(data);
}

// Safe validation (returns null on failure instead of throwing)
export function safeValidateCampaignRequest(data: unknown): CampaignGenerationRequest | null {
  const result = CampaignGenerationRequestSchema.safeParse(data);
  return result.success ? result.data : null;
}
