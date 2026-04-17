"""Tests for config_loader - YAML configuration loading."""


class TestConfigLoader:
    """Test city and festival config loading."""

    def test_load_cities_returns_dict(self):
        """load_cities should return a dictionary."""
        from backend.services.config_loader import load_cities

        result = load_cities()
        assert isinstance(result, dict)

    def test_load_festivals_returns_dict(self):
        """load_festivals should return a dictionary."""
        from backend.services.config_loader import load_festivals

        result = load_festivals()
        assert isinstance(result, dict)

    def test_load_cities_contains_known_cities(self):
        """Should contain at least some known Indian cities."""
        from backend.services.config_loader import load_cities

        cities = load_cities()
        # At least one city should be present if config exists
        if cities:
            keys = [k.lower() for k in cities.keys()]
            known = {
                "mumbai",
                "delhi",
                "jaipur",
                "bangalore",
                "chennai",
                "kolkata",
                "lucknow",
            }
            assert len(known & set(keys)) > 0, f"No known cities found in: {keys}"

    def test_load_festivals_contains_known_festivals(self):
        """Should contain at least some known Indian festivals."""
        from backend.services.config_loader import load_festivals

        festivals = load_festivals()
        if festivals:
            keys = [k.lower() for k in festivals.keys()]
            known = {"diwali", "holi", "eid", "navratri", "christmas", "pongal"}
            found = [k for k in keys if any(f in k for f in known)]
            assert len(found) > 0, f"No known festivals found in: {keys}"

    def test_load_cities_is_cached(self):
        """Subsequent calls should return same object (lru_cache)."""
        from backend.services.config_loader import load_cities

        result1 = load_cities()
        result2 = load_cities()
        # lru_cache should return the exact same object
        assert result1 is result2

    def test_load_festivals_is_cached(self):
        """Subsequent calls should return same object (lru_cache)."""
        from backend.services.config_loader import load_festivals

        result1 = load_festivals()
        result2 = load_festivals()
        assert result1 is result2
