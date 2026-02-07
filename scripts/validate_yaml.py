from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONFIG_DIR = ROOT / "config"
CITY_PATH = CONFIG_DIR / "cities.yaml"
FESTIVAL_PATH = CONFIG_DIR / "festivals.yaml"


def _is_non_empty(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (list, dict, set, tuple)):
        return len(value) > 0
    return True


def _load_yaml(path: Path) -> Tuple[Dict[str, Any], List[str]]:
    errors: List[str] = []
    if not path.exists():
        return {}, [f"Missing file: {path}"]
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except Exception as exc:
        return {}, [f"Failed to parse {path}: {exc}"]
    if not isinstance(data, dict):
        return {}, [f"Top-level YAML must be a mapping in {path}"]
    return data, errors


def _validate_required_fields(
    obj: Dict[str, Any],
    required_fields: List[str],
    context: str,
    errors: List[str],
) -> None:
    for field in required_fields:
        if field not in obj or not _is_non_empty(obj.get(field)):
            errors.append(f"{context}: missing or empty '{field}'")


def validate_cities(data: Dict[str, Any]) -> Tuple[List[str], List[str]]:
    errors: List[str] = []
    warnings: List[str] = []

    cities = data.get("cities")
    if not isinstance(cities, dict) or not cities:
        errors.append("cities.yaml: 'cities' must be a non-empty mapping")
        return errors, warnings

    required_fields = [
        "display_name",
        "state",
        "region",
        "tier",
        "primary_language",
        "key_festivals",
    ]

    for city_key, city_obj in cities.items():
        context = f"cities.yaml: city '{city_key}'"
        if not isinstance(city_key, str) or city_key.strip() != city_key.lower():
            warnings.append(f"{context}: city key should be lowercase")
        if not isinstance(city_obj, dict):
            errors.append(f"{context}: value must be a mapping")
            continue

        _validate_required_fields(city_obj, required_fields, context, errors)

        key_festivals = city_obj.get("key_festivals")
        if not isinstance(key_festivals, list) or not key_festivals:
            errors.append(f"{context}: 'key_festivals' must be a non-empty list")
        else:
            for idx, entry in enumerate(key_festivals):
                if not isinstance(entry, dict) or not entry.get("name"):
                    errors.append(f"{context}: key_festivals[{idx}] must include a name")

        cultural_context = city_obj.get("cultural_context")
        if cultural_context is None:
            warnings.append(f"{context}: missing 'cultural_context' (recommended)")
        elif not isinstance(cultural_context, dict):
            errors.append(f"{context}: 'cultural_context' must be a mapping")

    return errors, warnings


def validate_festivals(data: Dict[str, Any]) -> Tuple[List[str], List[str]]:
    errors: List[str] = []
    warnings: List[str] = []

    festivals = data.get("festivals")
    if not isinstance(festivals, dict) or not festivals:
        errors.append("festivals.yaml: 'festivals' must be a non-empty mapping")
        return errors, warnings

    required_fields = [
        "id",
        "names",
        "timing",
        "regional_variations",
        "business_insights",
        "commercial_rating",
    ]

    for festival_key, festival_obj in festivals.items():
        context = f"festivals.yaml: festival '{festival_key}'"
        if not isinstance(festival_key, str) or festival_key.strip() != festival_key.lower():
            warnings.append(f"{context}: festival key should be lowercase")
        if not isinstance(festival_obj, dict):
            errors.append(f"{context}: value must be a mapping")
            continue

        _validate_required_fields(festival_obj, required_fields, context, errors)

        names = festival_obj.get("names")
        if not isinstance(names, dict) or not names:
            errors.append(f"{context}: 'names' must be a non-empty mapping")

        timing = festival_obj.get("timing")
        if not isinstance(timing, dict) or not timing:
            errors.append(f"{context}: 'timing' must be a non-empty mapping")

        regional_variations = festival_obj.get("regional_variations")
        if not isinstance(regional_variations, dict) or not regional_variations:
            errors.append(f"{context}: 'regional_variations' must be a non-empty mapping")
        else:
            for city_key, regional in regional_variations.items():
                region_context = f"{context} regional '{city_key}'"
                if not isinstance(regional, dict):
                    errors.append(f"{region_context}: value must be a mapping")
                    continue
                if not _is_non_empty(regional.get("avg_sales_uplift_percent")):
                    errors.append(f"{region_context}: missing 'avg_sales_uplift_percent'")
                if "peak_shopping_window" not in regional:
                    warnings.append(f"{region_context}: missing 'peak_shopping_window' (optional)")

        business_insights = festival_obj.get("business_insights")
        if not isinstance(business_insights, dict) or not business_insights:
            errors.append(f"{context}: 'business_insights' must be a non-empty mapping")
        else:
            for business_key, insight in business_insights.items():
                insight_context = f"{context} business '{business_key}'"
                if not isinstance(insight, dict):
                    errors.append(f"{insight_context}: value must be a mapping")
                    continue
                if not _is_non_empty(insight.get("demand_multiplier")):
                    errors.append(f"{insight_context}: missing 'demand_multiplier'")
                if not _is_non_empty(insight.get("key_products")):
                    warnings.append(f"{insight_context}: missing 'key_products' (recommended)")

    return errors, warnings


def main() -> int:
    cities_data, city_load_errors = _load_yaml(CITY_PATH)
    festivals_data, festival_load_errors = _load_yaml(FESTIVAL_PATH)

    errors: List[str] = []
    warnings: List[str] = []

    errors.extend(city_load_errors)
    errors.extend(festival_load_errors)

    city_errors, city_warnings = validate_cities(cities_data)
    festival_errors, festival_warnings = validate_festivals(festivals_data)

    errors.extend(city_errors)
    errors.extend(festival_errors)
    warnings.extend(city_warnings)
    warnings.extend(festival_warnings)

    if errors:
        print("YAML validation failed:")
        for error in errors:
            print(f"  ERROR: {error}")

    if warnings:
        print("YAML validation warnings:")
        for warning in warnings:
            print(f"  WARN: {warning}")

    if errors:
        print(f"Validation complete with {len(errors)} error(s) and {len(warnings)} warning(s).")
        return 1

    city_count = len((cities_data.get("cities") or {}) if isinstance(cities_data, dict) else {})
    festival_count = len((festivals_data.get("festivals") or {}) if isinstance(festivals_data, dict) else {})
    print(
        "YAML validation passed with "
        f"{len(warnings)} warning(s). "
        f"Cities: {city_count}, Festivals: {festival_count}."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
