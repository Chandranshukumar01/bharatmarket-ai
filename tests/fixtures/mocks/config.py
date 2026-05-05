"""Config Loader Fixtures - Storage Cleanup Risk Elimination

Shared fixtures for config loader testing to eliminate the 11+ manual
NamedTemporaryFile invocations in test_config_loader.py.

V5 Audit Fix: Replaces manual tempfile logic with reliable pytest fixtures.
"""

import os
import tempfile
from collections.abc import Generator
from pathlib import Path

import pytest
import yaml


@pytest.fixture
def temp_cities_file() -> Generator[str, None, None]:
    """Create temporary cities.yaml file in config subdirectory.

    Replaces manual NamedTemporaryFile in test_config_loader.py:
    - test_load_cities_returns_dict
    - test_load_cities_parses_yaml
    - test_load_cities_singleton_caching

    V5 FIX: Creates file in config/ subdirectory to match config_loader expectations.
    """
    # Create temp directory with config subdirectory
    temp_dir = tempfile.mkdtemp()
    config_dir = Path(temp_dir) / "config"
    config_dir.mkdir()

    temp_path = config_dir / "cities.yaml"
    with open(temp_path, "w", encoding="utf-8") as f:
        yaml.dump(
            {
                "cities": {
                    "mumbai": {
                        "name": "Mumbai",
                        "state": "Maharashtra",
                        "population": 20000000,
                    },
                    "delhi": {
                        "name": "Delhi",
                        "state": "Delhi",
                        "population": 30000000,
                    },
                }
            },
            f,
        )

    yield str(temp_path)

    # Cleanup
    try:
        import shutil

        shutil.rmtree(temp_dir)
    except FileNotFoundError:
        pass


@pytest.fixture
def temp_festivals_file() -> Generator[str, None, None]:
    """Create temporary festivals.yaml file in config subdirectory.

    Replaces manual NamedTemporaryFile in test_config_loader.py:
    - test_load_festivals_returns_dict
    - test_load_festivals_parses_yaml
    - test_load_festivals_singleton_caching

    V5 FIX: Creates file in config/ subdirectory to match config_loader expectations.
    """
    # Create temp directory with config subdirectory
    temp_dir = tempfile.mkdtemp()
    config_dir = Path(temp_dir) / "config"
    config_dir.mkdir()

    temp_path = config_dir / "festivals.yaml"
    with open(temp_path, "w", encoding="utf-8") as f:
        yaml.dump(
            {
                "festivals": {
                    "diwali": {
                        "name": "Diwali",
                        "month": "October/November",
                        "duration_days": 5,
                    },
                    "holi": {
                        "name": "Holi",
                        "month": "March",
                        "duration_days": 2,
                    },
                }
            },
            f,
        )

    yield str(temp_path)

    # Cleanup
    try:
        import shutil

        shutil.rmtree(temp_dir)
    except FileNotFoundError:
        pass


@pytest.fixture
def temp_empty_cities_file() -> Generator[str, None, None]:
    """Create empty cities.yaml file."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump({"cities": {}}, f)
        temp_path = f.name

    yield temp_path

    try:
        os.unlink(temp_path)
    except FileNotFoundError:
        pass


@pytest.fixture
def temp_empty_festivals_file() -> Generator[str, None, None]:
    """Create empty festivals.yaml file."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump({"festivals": {}}, f)
        temp_path = f.name

    yield temp_path

    try:
        os.unlink(temp_path)
    except FileNotFoundError:
        pass


@pytest.fixture
def temp_invalid_yaml_file() -> Generator[str, None, None]:
    """Create invalid YAML file."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        f.write("invalid: yaml: content: [[[")
        temp_path = f.name

    yield temp_path

    try:
        os.unlink(temp_path)
    except FileNotFoundError:
        pass


@pytest.fixture
def temp_unicode_config_file() -> Generator[str, None, None]:
    """Create Unicode config file.

    Replaces manual NamedTemporaryFile in:
    - test_unicode_in_config
    """
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False, encoding="utf-8") as f:
        yaml.dump(
            {
                "cities": {
                    "मुंबई": {"name": "मुंबई", "state": "महाराष्ट्र"},
                }
            },
            f,
            allow_unicode=True,
        )
        temp_path = f.name

    yield temp_path

    try:
        os.unlink(temp_path)
    except FileNotFoundError:
        pass


@pytest.fixture
def temp_large_config_file() -> Generator[str, None, None]:
    """Create large config file with 1000 cities.

    Replaces manual NamedTemporaryFile in:
    - test_large_config_file
    """
    cities = {f"city_{i}": {"name": f"City {i}"} for i in range(1000)}

    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump({"cities": cities}, f)
        temp_path = f.name

    yield temp_path

    try:
        os.unlink(temp_path)
    except FileNotFoundError:
        pass


@pytest.fixture
def temp_nested_config_file() -> Generator[str, None, None]:
    """Create deeply nested config file.

    Replaces manual NamedTemporaryFile in:
    - test_nested_config_structure
    """
    config = {
        "cities": {
            "mumbai": {
                "name": "Mumbai",
                "areas": {
                    "south": {"pincode": "400001"},
                    "north": {"pincode": "400051"},
                },
                "demographics": {
                    "population": {
                        "total": 20000000,
                        "density": 25000,
                    }
                },
            }
        }
    }

    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump(config, f)
        temp_path = f.name

    yield temp_path

    try:
        os.unlink(temp_path)
    except FileNotFoundError:
        pass


@pytest.fixture
def temp_single_city_file() -> Generator[str, None, None]:
    """Create single city config file.

    Replaces manual NamedTemporaryFile in:
    - test_reset_then_load_fresh
    """
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump({"cities": {"city1": {"name": "City1"}}}, f)
        temp_path = f.name

    yield temp_path

    try:
        os.unlink(temp_path)
    except FileNotFoundError:
        pass
