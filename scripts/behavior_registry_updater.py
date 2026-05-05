#!/usr/bin/env python3
"""
Behavior Registry Updater - CLEAN ASCII VERSION
Updates BEHAVIOR_REGISTRY.json with new business logic tests
"""

import json
import re
from datetime import datetime
from pathlib import Path

BASE_PATH = Path("e:/MBA CSE project/bharatmarket-ai")


class BehaviorRegistryUpdater:
    def __init__(self):
        self.base_path = BASE_PATH
        self.registry_path = self.base_path / "memory/test/BEHAVIOR_REGISTRY.json"

    def load_registry(self) -> dict:
        try:
            with open(self.registry_path, encoding="utf-8") as f:
                return json.load(f)
        except FileNotFoundError:
            return {"behaviors": {}, "behavior_coverage": {}, "metadata": {}}

    def scan_tests_for_ids(self) -> dict[str, list[str]]:
        """Scan test files for BEHAVIOR_IDs"""
        test_ids = {}
        test_dirs = [
            "tests/unit",
            "tests/integration",
            "tests/architecture",
            "tests/contract",
            "tests/resilience",
        ]

        for test_dir in test_dirs:
            dir_path = self.base_path / test_dir
            if dir_path.exists():
                for filepath in dir_path.rglob("test_*.py"):
                    content = filepath.read_text(encoding="utf-8")
                    ids = re.findall(r"BEHAVIOR_ID:\s*(\w+_\d+)", content)
                    if ids:
                        rel_path = str(filepath.relative_to(self.base_path))
                        test_ids[rel_path] = ids
        return test_ids

    def create_behavior_entry(self, behavior_id: str, test_file: str) -> dict:
        """Create a standard behavior entry"""
        # Simple heuristic for domain
        domain = "unknown"
        if "consent" in test_file.lower():
            domain = "business.consent"
        elif "prediction" in test_file.lower():
            domain = "business.prediction"
        elif "orchestrator" in test_file.lower():
            domain = "business.orchestration"

        return {
            "behavior_id": behavior_id,
            "description": f"Automated behavior entry for {behavior_id}",
            "domain": domain,
            "test_file": test_file,
            "layer": "integration" if "integration" in test_file else "unit",
            "markers": ["business_logic", "mutation_target"],
            "created_at": datetime.now().strftime("%Y-%m-%d"),
            "last_verified": datetime.now().strftime("%Y-%m-%d"),
            "final_classification": "ESSENTIAL",
        }

    def update(self):
        print("=" * 80)
        print("BEHAVIOR REGISTRY UPDATER (CLEAN)")
        print("=" * 80)

        registry = self.load_registry()
        found_test_ids = self.scan_tests_for_ids()

        added_count = 0
        for test_file, ids in found_test_ids.items():
            for bid in ids:
                if bid not in registry["behaviors"]:
                    registry["behaviors"][bid] = self.create_behavior_entry(bid, test_file)
                    added_count += 1

        # Save
        with open(self.registry_path, "w", encoding="utf-8") as f:
            json.dump(registry, f, indent=2)

        print(f"Added {added_count} new behaviors to registry")
        print("Update complete")


if __name__ == "__main__":
    updater = BehaviorRegistryUpdater()
    updater.update()
