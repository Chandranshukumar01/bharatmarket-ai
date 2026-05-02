"""Prompt Performance Analytics API.

View A/B test results and identify winning prompt variants.
"""

from __future__ import annotations


from fastapi import APIRouter, HTTPException, Query

from backend.domain.ai.prompt_optimizer import get_prompt_optimizer

router = APIRouter(tags=["Prompt Optimization"])


@router.get("/performance")
async def get_prompt_performance(
    test_id: str = Query("campaign_generation", description="Test identifier"),
    min_samples: int = Query(10, description="Minimum samples for valid comparison"),
):
    """
    Get A/B test performance for different prompt variants.

    Returns ROAS (Return on Ad Spend), conversion rates, and CTR
    for each prompt variant being tested.

    **Example Response:**
    ```json
    {
      "test_id": "campaign_generation",
      "variants": {
        "basic": {
          "avg_roas": 1.4,
          "avg_conversion_rate": 0.032,
          "sample_size": 50
        },
        "cultural_deep": {
          "avg_roas": 2.8,
          "avg_conversion_rate": 0.058,
          "sample_size": 50
        }
      },
      "winner": {
        "name": "cultural_deep",
        "avg_roas": 2.8
      }
    }
    ```
    """
    optimizer = get_prompt_optimizer()

    results = await optimizer.get_variant_performance(test_id, min_samples)

    if "error" in results:
        raise HTTPException(status_code=500, detail=results["error"])

    return results


@router.get("/variants")
async def list_prompt_variants(
    test_id: str = Query("campaign_generation", description="Test identifier"),
):
    """
    List all available prompt variants for a test.

    Shows the different prompt versions being tested.
    """
    optimizer = get_prompt_optimizer()

    variants = optimizer.get_all_variants(test_id)

    return {
        "test_id": test_id,
        "variants": [
            {"name": v.name, "version": v.version, "description": v.description}
            for v in variants
        ],
        "total_variants": len(variants),
    }


@router.get("/comparison-table")
async def get_prompt_comparison_table():
    """
    Get side-by-side comparison of prompt variants with performance.

    Perfect for identifying which prompt style works best.
    """
    optimizer = get_prompt_optimizer()

    results = await optimizer.get_variant_performance(
        "campaign_generation", min_samples=5
    )

    variants_data = results.get("variants", {})

    # Build comparison table
    comparison = []
    for variant_name, data in variants_data.items():
        comparison.append(
            {
                "variant": variant_name,
                "avg_roas": data.get("avg_roas", 0),
                "conversion_rate": f"{data.get('avg_conversion_rate', 0):.1%}",
                "ctr": f"{data.get('avg_ctr', 0):.1%}",
                "sample_size": data.get("sample_size", 0),
                "status": "🏆 Winner"
                if results.get("winner", {}).get("name") == variant_name
                else "Testing",
            }
        )

    # Sort by ROAS
    comparison.sort(key=lambda x: x["avg_roas"], reverse=True)

    return {
        "title": "Prompt Variant Performance Comparison",
        "comparison": comparison,
        "insights": [
            (
                f"'{comparison[0]['variant']}' leads with ROAS of {comparison[0]['avg_roas']}"
                if comparison
                else "Collecting data..."
            ),
            f"Sample sizes: {[c['sample_size'] for c in comparison]}",
            "Recommendation: Use winning variant for 80% of campaigns, continue testing others 20%",
        ],
        "last_updated": results.get("last_updated"),
    }


@router.get("/recommendations")
async def get_prompt_recommendations():
    """
    Get actionable recommendations based on prompt A/B test results.
    """
    optimizer = get_prompt_optimizer()

    results = await optimizer.get_variant_performance(
        "campaign_generation", min_samples=10
    )

    winner = results.get("winner")
    variants = results.get("variants", {})

    recommendations = []

    if winner:
        winner_name = winner["name"]
        winner_roas = winner["avg_roas"]

        recommendations.append(
            {
                "priority": "HIGH",
                "action": f"Use '{winner_name}' variant as default",
                "reason": f"ROAS of {winner_roas} beats other variants",
                "impact": f"Estimated +{winner_roas - 1.0:.1f}x revenue per rupee spent",
            }
        )

        # Compare to others
        for name, data in variants.items():
            if name != winner_name:
                diff = winner_roas - data.get("avg_roas", 0)
                if diff > 0.5:
                    recommendations.append(
                        {
                            "priority": "MEDIUM",
                            "action": f"Phase out '{name}' variant",
                            "reason": f"Underperforms winner by {diff:.1f} ROAS",
                            "impact": "Reallocate traffic to winning variant",
                        }
                    )
    else:
        recommendations.append(
            {
                "priority": "HIGH",
                "action": "Continue collecting data",
                "reason": f"Need {results.get('min_samples_required', 10)} samples per variant",
                "current_samples": {
                    name: data.get("sample_size", 0) for name, data in variants.items()
                },
            }
        )

    return {
        "test_status": results.get("test_status", "unknown"),
        "winner": winner,
        "recommendations": recommendations,
        "next_steps": [
            "Record campaign outcomes via POST /api/v1/campaigns/analytics/{id}/outcome",
            "Monitor this endpoint weekly for winner determination",
            "Implement winning variant in production",
        ],
    }
