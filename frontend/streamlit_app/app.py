import os
import requests
import streamlit as st

try:
    import pandas as pd
except Exception:
    pd = None


BACKEND_URL = os.getenv("BACKEND_URL", "http://backend:8000")
API_KEY = os.getenv("API_KEY", "")


@st.cache_resource
def get_session() -> requests.Session:
    return requests.Session()


@st.cache_data(ttl=30)
def fetch_backend_status(base_url: str, api_key: str) -> dict:
    session = get_session()
    headers = {"x-api-key": api_key} if api_key else None
    response = session.get(f"{base_url}/", headers=headers, timeout=10)
    response.raise_for_status()
    return response.json()


@st.cache_data(ttl=60)
def fetch_backend_config(base_url: str, api_key: str) -> dict:
    try:
        return fetch_backend_status(base_url, api_key)
    except Exception:
        return {}


@st.cache_data(ttl=20)
def fetch_history(base_url: str, api_key: str, kind: str, limit: int = 50) -> dict:
    session = get_session()
    headers = {"x-api-key": api_key} if api_key else None
    response = session.get(
        f"{base_url}/api/v1/history/{kind}",
        params={"limit": limit},
        headers=headers,
        timeout=10,
    )
    response.raise_for_status()
    return response.json()


@st.cache_data(ttl=20)
def fetch_overview_metrics(base_url: str, api_key: str) -> dict:
    session = get_session()
    headers = {"x-api-key": api_key} if api_key else None
    response = session.get(
        f"{base_url}/api/v1/analytics/metrics/overview",
        headers=headers,
        timeout=10,
    )
    response.raise_for_status()
    return response.json()


st.set_page_config(page_title="BharatMarket AI", layout="centered")

st.title("BharatMarket AI")
st.caption("Hyperlocal marketing intelligence demo")
st.caption(f"Backend: {BACKEND_URL}")

with st.expander("Backend status", expanded=False):
    try:
        st.json(fetch_backend_status(BACKEND_URL, API_KEY))
    except Exception as e:
        st.error(str(e))

page = st.sidebar.radio("Page", ["Generate", "Dashboard"], index=0)

if page == "Generate":
    st.header("Generate Campaign")

    backend_config = fetch_backend_config(BACKEND_URL, API_KEY)
    city_options = backend_config.get("target_cities", ["jaipur", "lucknow", "surat"])
    business_options = backend_config.get("target_business_types", ["jewelry", "textiles", "electronics"])

    city = st.selectbox("City", city_options, index=0, help="Target city for the campaign.")
    business_type = st.selectbox(
        "Business type",
        business_options,
        index=0,
        help="Primary business category for the campaign.",
    )
    festival = st.text_input("Festival ID", value="dhanteras_2024", help="Example: diwali_2024")
    budget = st.number_input(
        "Budget (INR)",
        min_value=1000.0,
        value=25000.0,
        step=500.0,
        help="Approximate marketing budget for this campaign.",
    )
    languages = st.multiselect(
        "Languages",
        ["hindi", "english", "gujarati", "tamil"],
        default=["hindi"],
        help="Select one or more languages for campaign copy.",
    )

    if st.button("Generate", type="primary"):
        payload = {
            "city": city,
            "business_type": business_type,
            "festival": festival,
            "budget": float(budget),
            "languages": languages or ["hindi"],
            "channels": ["whatsapp"],
        }
        try:
            session = get_session()
            headers = {"x-api-key": API_KEY} if API_KEY else None
            r = session.post(
                f"{BACKEND_URL}/api/v1/campaigns/generate",
                json=payload,
                headers=headers,
                timeout=60,
            )
            if r.status_code >= 400:
                st.error(f"Error {r.status_code}: {r.text}")
            else:
                st.success("Campaign generated")
                st.json(r.json())
        except Exception as e:
            st.error(str(e))

    st.divider()
    st.header("Festival Prediction")

    avg_sales = st.number_input(
        "Historical avg daily sales (INR)",
        min_value=0.0,
        value=50000.0,
        step=1000.0,
        help="Provide a baseline daily sales figure to estimate uplift.",
    )

    if st.button("Predict uplift"):
        payload = {
            "city": city,
            "business_type": business_type,
            "festival": festival,
            "historical_avg_daily_sales": float(avg_sales),
        }
        try:
            session = get_session()
            headers = {"x-api-key": API_KEY} if API_KEY else None
            r = session.post(
                f"{BACKEND_URL}/api/v1/predictions/festival",
                json=payload,
                headers=headers,
                timeout=60,
            )
            if r.status_code >= 400:
                st.error(f"Error {r.status_code}: {r.text}")
            else:
                st.success("Prediction ready")
                st.json(r.json())
        except Exception as e:
            st.error(str(e))

else:
    st.header("Dashboard")
    try:
        overview = fetch_overview_metrics(BACKEND_URL, API_KEY)
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Total predictions", overview.get("total_predictions", 0))
        c2.metric("Campaigns generated", overview.get("total_campaigns_generated", 0))
        c3.metric("Avg cultural score", overview.get("avg_cultural_safety_score", 0.0))
        c4.metric("Avg prediction confidence", overview.get("avg_prediction_accuracy", 0.0))
    except Exception as e:
        st.warning(f"Overview metrics unavailable: {e}")

    st.subheader("Recent Campaign Generations")
    campaigns_payload = {}
    try:
        campaigns_payload = fetch_history(BACKEND_URL, API_KEY, "campaigns", limit=50)
    except Exception as e:
        st.warning(f"Campaign history unavailable: {e}")
    campaign_items = (campaigns_payload or {}).get("items", [])
    if campaign_items:
        if pd is not None:
            st.dataframe(pd.DataFrame(campaign_items), use_container_width=True)
        else:
            st.json(campaign_items)
    else:
        st.info("No campaign history found yet (or Postgres not configured).")

    st.subheader("Recent Festival Predictions")
    predictions_payload = {}
    try:
        predictions_payload = fetch_history(BACKEND_URL, API_KEY, "predictions", limit=50)
    except Exception as e:
        st.warning(f"Prediction history unavailable: {e}")
    prediction_items = (predictions_payload or {}).get("items", [])
    if prediction_items:
        if pd is not None:
            st.dataframe(pd.DataFrame(prediction_items), use_container_width=True)
        else:
            st.json(prediction_items)
    else:
        st.info("No prediction history found yet (or Postgres not configured).")
