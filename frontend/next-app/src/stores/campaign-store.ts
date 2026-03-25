import { create } from 'zustand';
import { persist } from 'zustand/middleware';

export interface Campaign {
  id: string;
  city: string;
  festival: string;
  business_type: string;
  budget: number;
  languages: string[];
  tone: string;
  optimize_revenue: boolean;
  results: CampaignResult[];
  status: 'generating' | 'completed' | 'failed';
  created_at: string;
  updated_at: string;
  error?: string;
}

export interface CampaignResult {
  language: string;
  content: string;
  headline?: string;
  call_to_action?: string;
  estimated_reach?: number;
  confidence_score?: number;
}

interface CampaignState {
  campaigns: Campaign[];
  currentGeneration: Campaign | null;
  isGenerating: boolean;
  generationProgress: number;
  
  // Actions
  addCampaign: (campaign: Campaign) => void;
  updateCampaign: (id: string, updates: Partial<Campaign>) => void;
  deleteCampaign: (id: string) => void;
  setCurrentGeneration: (campaign: Campaign | null) => void;
  setIsGenerating: (isGenerating: boolean) => void;
  setGenerationProgress: (progress: number) => void;
  addCampaignResult: (campaignId: string, result: CampaignResult) => void;
  getCampaignById: (id: string) => Campaign | undefined;
  getRecentCampaigns: (limit?: number) => Campaign[];
}

export const useCampaignStore = create<CampaignState>()(
  persist(
    (set, get) => ({
      campaigns: [],
      currentGeneration: null,
      isGenerating: false,
      generationProgress: 0,

      addCampaign: (campaign) =>
        set((state) => ({
          campaigns: [campaign, ...state.campaigns],
        })),

      updateCampaign: (id, updates) =>
        set((state) => ({
          campaigns: state.campaigns.map((c) =>
            c.id === id
              ? { ...c, ...updates, updated_at: new Date().toISOString() }
              : c
          ),
        })),

      deleteCampaign: (id) =>
        set((state) => ({
          campaigns: state.campaigns.filter((c) => c.id !== id),
        })),

      setCurrentGeneration: (campaign) =>
        set({ currentGeneration: campaign }),

      setIsGenerating: (isGenerating) =>
        set({ isGenerating }),

      setGenerationProgress: (progress) =>
        set({ generationProgress: progress }),

      addCampaignResult: (campaignId, result) =>
        set((state) => ({
          campaigns: state.campaigns.map((c) =>
            c.id === campaignId
              ? {
                  ...c,
                  results: [...(c.results || []), result],
                  updated_at: new Date().toISOString(),
                }
              : c
          ),
        })),

      getCampaignById: (id) => {
        return get().campaigns.find((c) => c.id === id);
      },

      getRecentCampaigns: (limit = 10) => {
        return get().campaigns.slice(0, limit);
      },
    }),
    {
      name: 'campaign-storage',
      partialize: (state) => ({ campaigns: state.campaigns }),
    }
  )
);

// Selector hooks for optimized re-renders
export const useRecentCampaigns = (limit = 5) =>
  useCampaignStore((state) => state.campaigns.slice(0, limit));

export const useCurrentGeneration = () =>
  useCampaignStore((state) => state.currentGeneration);

export const useIsGenerating = () =>
  useCampaignStore((state) => state.isGenerating);
