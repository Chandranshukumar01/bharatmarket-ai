from pathlib import Path
import pandas as pd
import json

def _build_example(row):
    # Mimic the logic in indexer
    text_parts = [
        str(row.get("headline", "")),
        str(row.get("offer_details", "")),
        str(row.get("content_snippet", "")),
        str(row.get("offer", "")) # Added 'offer' fallback
    ]
    # Filter 'nan' string from pandas
    valid_parts = [p for p in text_parts if p and p.lower() != "nan"]
    text = " ".join(valid_parts).strip()
    
    print(f"DEBUG ROW: {row.get('headline')} | Text: '{text}'")
    
    return {"text": text}

def test_load():
    data_dir = Path("data/raw/newspapers")
    csv_files = list(data_dir.glob("*.csv"))
    print(f"Found {len(csv_files)} files")
    
    count = 0
    for csv_path in csv_files:
        print(f"Reading {csv_path}")
        df = pd.read_csv(csv_path)
        print(f"Columns: {df.columns.tolist()}")
        for i, row in df.iterrows():
            ex = _build_example(row.to_dict())
            if ex["text"]:
                count += 1
                
    print(f"Total valid examples: {count}")

if __name__ == "__main__":
    test_load()
