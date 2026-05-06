/**
 * Advanced Filtering Engine
 * Client-side filtering with pre-indexed data structures
 * Optimized for performance within Vercel free tier constraints
 */

interface FilterCriteria {
  cities?: string[];
  festivals?: string[];
  businessTypes?: string[];
  languages?: string[];
  dateRange?: { from: string; to: string };
  culturalScoreRange?: { min: number; max: number };
  roiRange?: { min: number; max: number };
  searchTerm?: string;
}

interface IndexedCampaign {
  id: string;
  city: string;
  festival: string;
  business_type: string;
  language: string;
  cultural_score: number;
  expected_roi: number;
  created_at: string;
  // Indexed fields for fast lookup
  cityIndex: string;
  festivalIndex: string;
  businessIndex: string;
  languageIndex: string;
  dateIndex: string;
  scoreIndex: number;
  roiIndex: number;
}

class FilteringEngine {
  private static instance: FilteringEngine;
  private indices: Map<string, Set<string>> = new Map();
  private scoreRanges: Map<string, { min: number; max: number }> = new Map();
  private dateIndex: Map<string, string[]> = new Map();
  private searchIndex: Map<string, Set<string>> = new Map();

  private constructor() {}

  static getInstance(): FilteringEngine {
    if (!FilteringEngine.instance) {
      FilteringEngine.instance = new FilteringEngine();
    }
    return FilteringEngine.instance;
  }

  /**
   * Index campaign data for fast filtering
   */
  indexCampaigns(campaigns: IndexedCampaign[]): void {
    // Clear existing indices
    this.indices.clear();
    this.scoreRanges.clear();
    this.dateIndex.clear();
    this.searchIndex.clear();

    // Build indices
    campaigns.forEach(campaign => {
      // Field-specific indices
      this.addToIndex('cities', campaign.cityIndex, campaign.id);
      this.addToIndex('festivals', campaign.festivalIndex, campaign.id);
      this.addToIndex('businessTypes', campaign.businessIndex, campaign.id);
      this.addToIndex('languages', campaign.languageIndex, campaign.id);

      // Score ranges
      this.updateScoreRange('cultural', campaign.scoreIndex);
      this.updateScoreRange('roi', campaign.roiIndex);

      // Date indexing
      const dateKey = campaign.dateIndex;
      if (!this.dateIndex.has(dateKey)) {
        this.dateIndex.set(dateKey, []);
      }
      this.dateIndex.get(dateKey)?.push(campaign.id);

      // Search indexing (tokenize content)
      this.indexForSearch(campaign, campaign.id);
    });
  }

  /**
   * Apply filters to campaign data
   */
  filterCampaigns(campaigns: IndexedCampaign[], criteria: FilterCriteria): IndexedCampaign[] {
    let filteredIds = new Set(campaigns.map(c => c.id));

    // Apply each filter
    if (criteria.cities && criteria.cities.length > 0) {
      filteredIds = this.intersectSets(filteredIds, this.getMatchingIds('cities', criteria.cities));
    }

    if (criteria.festivals && criteria.festivals.length > 0) {
      filteredIds = this.intersectSets(filteredIds, this.getMatchingIds('festivals', criteria.festivals));
    }

    if (criteria.businessTypes && criteria.businessTypes.length > 0) {
      filteredIds = this.intersectSets(filteredIds, this.getMatchingIds('businessTypes', criteria.businessTypes));
    }

    if (criteria.languages && criteria.languages.length > 0) {
      filteredIds = this.intersectSets(filteredIds, this.getMatchingIds('languages', criteria.languages));
    }

    if (criteria.dateRange) {
      filteredIds = this.intersectSets(filteredIds, this.getDateRangeIds(criteria.dateRange));
    }

    if (criteria.culturalScoreRange) {
      filteredIds = this.intersectSets(filteredIds, this.getScoreRangeIds('cultural', criteria.culturalScoreRange));
    }

    if (criteria.roiRange) {
      filteredIds = this.intersectSets(filteredIds, this.getScoreRangeIds('roi', criteria.roiRange));
    }

    if (criteria.searchTerm) {
      filteredIds = this.intersectSets(filteredIds, this.getSearchResults(criteria.searchTerm));
    }

    // Return filtered campaigns
    return campaigns.filter(campaign => filteredIds.has(campaign.id));
  }

  /**
   * Get facet counts for current filter state
   */
  getFacetCounts(campaigns: IndexedCampaign[], currentFilters: FilterCriteria): Record<string, Record<string, number>> {
    const facets: Record<string, Record<string, number>> = {
      cities: {},
      festivals: {},
      businessTypes: {},
      languages: {}
    };

    // Temporarily remove current filter to get base counts
    const tempFilters = { ...currentFilters };
    delete tempFilters.cities;
    delete tempFilters.festivals;
    delete tempFilters.businessTypes;
    delete tempFilters.languages;

    const baseFiltered = this.filterCampaigns(campaigns, tempFilters);

    // Count occurrences
    baseFiltered.forEach(campaign => {
      facets.cities[campaign.city] = (facets.cities[campaign.city] || 0) + 1;
      facets.festivals[campaign.festival] = (facets.festivals[campaign.festival] || 0) + 1;
      facets.businessTypes[campaign.business_type] = (facets.businessTypes[campaign.business_type] || 0) + 1;
      facets.languages[campaign.language] = (facets.languages[campaign.language] || 0) + 1;
    });

    return facets;
  }

  /**
   * Serialize filter state to URL
   */
  serializeFilters(criteria: FilterCriteria): string {
    const params = new URLSearchParams();

    if (criteria.cities) params.set('cities', criteria.cities.join(','));
    if (criteria.festivals) params.set('festivals', criteria.festivals.join(','));
    if (criteria.businessTypes) params.set('business', criteria.businessTypes.join(','));
    if (criteria.languages) params.set('languages', criteria.languages.join(','));
    if (criteria.dateRange) {
      params.set('from', criteria.dateRange.from);
      params.set('to', criteria.dateRange.to);
    }
    if (criteria.culturalScoreRange) {
      params.set('cs_min', criteria.culturalScoreRange.min.toString());
      params.set('cs_max', criteria.culturalScoreRange.max.toString());
    }
    if (criteria.roiRange) {
      params.set('roi_min', criteria.roiRange.min.toString());
      params.set('roi_max', criteria.roiRange.max.toString());
    }
    if (criteria.searchTerm) params.set('q', criteria.searchTerm);

    return params.toString();
  }

  /**
   * Deserialize filter state from URL
   */
  deserializeFilters(queryString: string): FilterCriteria {
    const params = new URLSearchParams(queryString);
    const criteria: FilterCriteria = {};

    if (params.has('cities')) criteria.cities = params.get('cities')?.split(',') || [];
    if (params.has('festivals')) criteria.festivals = params.get('festivals')?.split(',') || [];
    if (params.has('business')) criteria.businessTypes = params.get('business')?.split(',') || [];
    if (params.has('languages')) criteria.languages = params.get('languages')?.split(',') || [];

    if (params.has('from') && params.has('to')) {
      criteria.dateRange = {
        from: params.get('from') || '',
        to: params.get('to') || ''
      };
    }

    if (params.has('cs_min') && params.has('cs_max')) {
      criteria.culturalScoreRange = {
        min: parseFloat(params.get('cs_min') || '0'),
        max: parseFloat(params.get('cs_max') || '100')
      };
    }

    if (params.has('roi_min') && params.has('roi_max')) {
      criteria.roiRange = {
        min: parseFloat(params.get('roi_min') || '0'),
        max: parseFloat(params.get('roi_max') || '100')
      };
    }

    if (params.has('q')) criteria.searchTerm = params.get('q') || '';

    return criteria;
  }

  // Private helper methods
  private addToIndex(indexName: string, value: string, id: string): void {
    const key = `${indexName}:${value.toLowerCase()}`;
    if (!this.indices.has(key)) {
      this.indices.set(key, new Set());
    }
    this.indices.get(key)?.add(id);
  }

  private updateScoreRange(type: string, value: number): void {
    const key = `range:${type}`;
    if (!this.scoreRanges.has(key)) {
      this.scoreRanges.set(key, { min: value, max: value });
    } else {
      const range = this.scoreRanges.get(key)!;
      range.min = Math.min(range.min, value);
      range.max = Math.max(range.max, value);
    }
  }

  private indexForSearch(campaign: IndexedCampaign, id: string): void {
    const searchableText = [
      campaign.city,
      campaign.festival,
      campaign.business_type,
      campaign.language
    ].join(' ').toLowerCase();

    const tokens = searchableText.split(/\s+/);
    tokens.forEach(token => {
      if (token.length > 2) { // Only index meaningful tokens
        const key = `search:${token}`;
        if (!this.searchIndex.has(key)) {
          this.searchIndex.set(key, new Set());
        }
        this.searchIndex.get(key)?.add(id);
      }
    });
  }

  private getMatchingIds(indexName: string, values: string[]): Set<string> {
    const result = new Set<string>();
    values.forEach(value => {
      const key = `${indexName}:${value.toLowerCase()}`;
      const ids = this.indices.get(key);
      if (ids) {
        ids.forEach(id => result.add(id));
      }
    });
    return result;
  }

  private getDateRangeIds(dateRange: { from: string; to: string }): Set<string> {
    const result = new Set<string>();
    const fromDate = new Date(dateRange.from);
    const toDate = new Date(dateRange.to);

    this.dateIndex.forEach((ids, dateStr) => {
      const date = new Date(dateStr);
      if (date >= fromDate && date <= toDate) {
        ids.forEach(id => result.add(id));
      }
    });

    return result;
  }

  private getScoreRangeIds(_type: string, _range: { min: number; max: number }): Set<string> {
    // This would typically use a more sophisticated range index
    // For simplicity, we'll return all IDs and let the main filter handle it
    return new Set(); // Placeholder - would implement proper range indexing
  }

  private getSearchResults(term: string): Set<string> {
    const tokens = term.toLowerCase().split(/\s+/);
    let result = new Set<string>();

    tokens.forEach((token, index) => {
      if (token.length > 2) {
        const key = `search:${token}`;
        const ids = this.searchIndex.get(key);
        if (ids) {
          if (index === 0) {
            result = new Set(ids);
          } else {
            result = this.intersectSets(result, ids);
          }
        }
      }
    });

    return result;
  }

  private intersectSets(set1: Set<string>, set2: Set<string>): Set<string> {
    return new Set([...set1].filter(id => set2.has(id)));
  }

  /**
   * Clear all indices
   */
  clearIndices(): void {
    this.indices.clear();
    this.scoreRanges.clear();
    this.dateIndex.clear();
    this.searchIndex.clear();
  }

  /**
   * Get index statistics
   */
  getIndexStats(): {
    totalIndices: number;
    totalCampaigns: number;
    memoryEstimate: string;
  } {
    let totalEntries = 0;
    this.indices.forEach(set => { totalEntries += set.size; });

    return {
      totalIndices: this.indices.size,
      totalCampaigns: totalEntries,
      memoryEstimate: `${Math.round((totalEntries * 50) / 1024)} KB`
    };
  }
}

export const filteringEngine = FilteringEngine.getInstance();

interface RawCampaign {
    id: string;
    city: string;
    festival: string;
    business_type: string;
    language: string;
    cultural_score: number;
    expected_roi: number;
    created_at: string;
}

// Utility function to prepare campaigns for indexing
export function prepareCampaignsForIndexing(campaigns: RawCampaign[]): IndexedCampaign[] {
  return campaigns.map(campaign => ({
    ...campaign,
    cityIndex: campaign.city.toLowerCase(),
    festivalIndex: campaign.festival.toLowerCase().replace(/\s+/g, '_'),
    businessIndex: campaign.business_type.toLowerCase().replace(/\s+/g, '_'),
    languageIndex: campaign.language.toLowerCase(),
    dateIndex: new Date(campaign.created_at).toISOString().split('T')[0],
    scoreIndex: Math.round(campaign.cultural_score * 100),
    roiIndex: Math.round(campaign.expected_roi * 10)
  }));
}
