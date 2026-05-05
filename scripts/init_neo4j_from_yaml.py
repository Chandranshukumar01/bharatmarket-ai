from __future__ import annotations

import hashlib

from apps.backend.services.clients import get_neo4j_driver
from apps.backend.services.config_loader import load_cities, load_festivals
from config.settings import get_settings


def _as_list(value) -> list:
    if isinstance(value, list):
        return value
    if value is None:
        return []
    return [value]


def _hash_embedding(text: str, dim: int) -> list:
    digest = hashlib.sha256((text or "").encode("utf-8")).digest()
    values = [b / 255.0 for b in digest]
    if dim <= len(values):
        return values[:dim]
    repeats = (dim // len(values)) + 1
    return (values * repeats)[:dim]


def seed_graph_from_yaml() -> int:
    """Seed a minimal graph schema in Neo4j from YAML data."""

    driver = get_neo4j_driver()
    if not driver:
        print("⚠️ Neo4j is not configured. Skipping graph seed.")
        return 0

    cities = load_cities()
    festivals = load_festivals()

    settings = get_settings()

    try:
        with driver.session() as session:
            session.run("CREATE CONSTRAINT IF NOT EXISTS FOR (c:City) REQUIRE c.name IS UNIQUE")
            session.run("CREATE CONSTRAINT IF NOT EXISTS FOR (f:Festival) REQUIRE f.name IS UNIQUE")
            session.run(
                "CREATE CONSTRAINT IF NOT EXISTS FOR (b:BusinessType) REQUIRE b.name IS UNIQUE"
            )
            session.run(
                f"CREATE VECTOR INDEX {settings.neo4j_vector_index} IF NOT EXISTS FOR (f:Festival) "
                "ON f.embedding OPTIONS { indexConfig: { `vector.dimensions`: $dimensions, `vector.similarity_function`: $similarity } }",
                dimensions=settings.neo4j_vector_dimensions,
                similarity=settings.neo4j_vector_similarity,
            )

            for city_key, city_obj in (cities or {}).items():
                if not isinstance(city_obj, dict):
                    city_obj = {}
                session.run(
                    "MERGE (c:City {name: $name}) "
                    "SET c.display_name = $display_name, c.state = $state, c.region = $region",
                    name=city_key,
                    display_name=city_obj.get("display_name") or city_key,
                    state=city_obj.get("state"),
                    region=city_obj.get("region"),
                )

            for festival_key, festival_obj in (festivals or {}).items():
                if not isinstance(festival_obj, dict):
                    festival_obj = {}

                embedding_text = " ".join(
                    [
                        festival_key,
                        str(festival_obj.get("names", {})),
                        str(festival_obj.get("timing", {})),
                        str(festival_obj.get("commercial_rating", "")),
                    ]
                ).strip()
                embedding = _hash_embedding(embedding_text, settings.neo4j_vector_dimensions)

                session.run(
                    "MERGE (f:Festival {name: $name}) "
                    "SET f.id = $id, f.commercial_rating = $rating, f.names = $names, f.timing = $timing, "
                    "f.embedding_text = $embedding_text, f.embedding = $embedding",
                    name=festival_key,
                    id=festival_obj.get("id"),
                    rating=festival_obj.get("commercial_rating"),
                    names=str(festival_obj.get("names", {})),
                    timing=str(festival_obj.get("timing", {})),
                    embedding_text=embedding_text,
                    embedding=embedding,
                )

                regional_variations = festival_obj.get("regional_variations") or {}
                if isinstance(regional_variations, dict):
                    for city_key, regional in regional_variations.items():
                        if not isinstance(regional, dict):
                            regional = {}
                        session.run(
                            "MERGE (c:City {name: $city}) "
                            "MERGE (f:Festival {name: $festival}) "
                            "MERGE (c)-[rel:HAS_FESTIVAL]->(f) "
                            "SET rel.avg_uplift_percent = $avg_uplift, "
                            "rel.peak_window = $peak_window, "
                            "rel.top_categories = $top_categories, "
                            "rel.demand_multiplier = $demand_multiplier",
                            city=city_key,
                            festival=festival_key,
                            avg_uplift=regional.get("avg_sales_uplift_percent"),
                            peak_window=_as_list(regional.get("peak_shopping_window")),
                            top_categories=_as_list(regional.get("top_categories")),
                            demand_multiplier=regional.get("demand_multiplier"),
                        )

                business_insights = festival_obj.get("business_insights") or {}
                if isinstance(business_insights, dict):
                    for business_key, insight in business_insights.items():
                        if not isinstance(insight, dict):
                            insight = {}
                        session.run(
                            "MERGE (b:BusinessType {name: $business_type}) "
                            "MERGE (f:Festival {name: $festival}) "
                            "MERGE (f)-[boost:BOOSTS]->(b) "
                            "SET boost.demand_multiplier = $demand_multiplier, "
                            "boost.key_products = $key_products, "
                            "boost.messaging_angle = $messaging_angle",
                            business_type=business_key,
                            festival=festival_key,
                            demand_multiplier=insight.get("demand_multiplier"),
                            key_products=_as_list(insight.get("key_products")),
                            messaging_angle=insight.get("messaging_angle"),
                        )
    finally:
        try:
            driver.close()
        except Exception:
            pass

    print("✅ Neo4j graph seeded from YAML.")
    return 1


def main() -> None:
    seed_graph_from_yaml()


if __name__ == "__main__":
    main()
