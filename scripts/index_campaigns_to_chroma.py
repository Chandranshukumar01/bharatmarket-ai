from __future__ import annotations

import argparse
from pathlib import Path
from typing import Dict, List

import pandas as pd

try:
    import pydantic
    from pydantic_settings import BaseSettings
    pydantic.BaseSettings = BaseSettings
except ImportError:
    pass

from apps.backend.services.rag_chroma import index_campaign_examples


def _build_example(row: Dict) -> Dict:
    text_parts = [
        str(row.get("headline", "")),
        str(row.get("offer", "")),
        str(row.get("content_snippet", "")),
    ]
    text = " ".join([part for part in text_parts if part and part != "nan"]).strip()

    metadata = {
        "city": str(row.get("city", "")).lower(),
        "festival": str(row.get("festival", row.get("keyword", ""))).lower(),
        "business_type": str(row.get("business_type", "")).lower(),
        "channel": "newspaper",
        "source": row.get("newspaper", ""),
        "source_url": row.get("source_url", ""),
    }

    return {
        "id": row.get("id"),
        "text": text,
        "metadata": metadata,
    }


def load_campaign_examples(data_dir: Path) -> List[Dict]:
    if not data_dir.exists():
        print(f"DEBUG: Directory not found: {data_dir}")
        return []

    print(f"DEBUG: Globbing CSVs in {data_dir}")
    csv_files = list(data_dir.glob("*.csv"))
    print(f"DEBUG: Found {len(csv_files)} CSV files: {[f.name for f in csv_files]}")
    
    examples: List[Dict] = []
    for csv_path in csv_files:
        print(f"DEBUG: Reading {csv_path}")
        try:
            df = pd.read_csv(csv_path)
            print(f"DEBUG: Read {len(df)} rows from {csv_path.name}")
            for i, row in df.iterrows():
                try:
                    example = _build_example(row.to_dict())
                    if example["text"]:
                        examples.append(example)
                except Exception as e:
                    print(f"DEBUG: Error building example row {i}: {e}")
        except Exception as e:
             print(f"DEBUG: Error reading CSV {csv_path}: {e}")
            
    return examples


def main() -> None:
    parser = argparse.ArgumentParser(description="Index campaign examples into Chroma.")
    parser.add_argument(
        "--data-dir",
        default="data/raw/newspapers",
        help="Directory containing campaign CSVs",
    )
    args = parser.parse_args()

    data_dir = Path(args.data_dir)
    print(f"DEBUG: Looking for CSVs in: {data_dir.absolute()}")
    examples = load_campaign_examples(data_dir)
    print(f"DEBUG: Found {len(examples)} examples to index.")
    
    if not examples:
        print("WARN: No campaign CSVs found (or empty). Run scripts/scrape_newspapers.py first.")
        return

    count = index_campaign_examples(examples)
    print(f"SUCCESS: Indexed {count} campaign examples into Chroma.")


if __name__ == "__main__":
    main()
