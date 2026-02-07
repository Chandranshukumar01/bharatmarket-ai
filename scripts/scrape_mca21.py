"""
Data Collection Script: Scrape MCA21 for SME Business Data
Ministry of Corporate Affairs - Company Master Data

Sources:
- https://www.mca.gov.in/
- MCA21 XBRL API (if available)
- Public company database

TODO: Replace with actual API calls when available
"""

import pandas as pd
import requests
from datetime import datetime
import json
from pathlib import Path

def scrape_mca21_companies(
    cities: list = ["jaipur", "lucknow", "surat"],
    business_types: list = ["jewelry", "textiles", "electronics"],
    output_dir: str = "./data/raw/mca21"
):
    """
    Scrape MCA21 database for SME company data
    
    Args:
        cities: Target cities to filter
        business_types: Business types to collect
        output_dir: Output directory for raw data
    
    Returns:
        DataFrame: Collected company data
    """
    print("🔍 Starting MCA21 data collection...")
    
    # Create output directory
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    
    # TODO: Implement actual MCA21 API calls
    # For now, create mock data structure
    
    mock_data = []
    for city in cities:
        for biz_type in business_types:
            # Mock company entries
            for i in range(5):
                mock_data.append({
                    "cin": f"U{city.upper()[:2]}{i:05d}",
                    "company_name": f"{city.title()} {biz_type.title()} #{i+1}",
                    "city": city,
                    "business_type": biz_type,
                    "incorporation_date": "2020-01-01",
                    "paid_up_capital": 1000000,
                    "authorized_capital": 5000000,
                    "status": "active",
                    "registration_number": f"GSTIN{i:08d}",
                    "data_source": "mca21_mock"
                })
    
    df = pd.DataFrame(mock_data)
    
    # Save raw data
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = f"{output_dir}/mca21_companies_{timestamp}.csv"
    df.to_csv(output_file, index=False)
    
    print(f"✅ Collected {len(df)} companies")
    print(f"📁 Saved to: {output_file}")
    
    return df


if __name__ == "__main__":
    companies = scrape_mca21_companies()
    print("\nSample data:")
    print(companies.head())
