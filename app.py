import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st

st.set_page_config(page_title="Commods Dashboard", layout="wide")

EIA_URL = "https://api.eia.gov/v2/petroleum/pri/spt/data/"
SERIES = {"RWTC": "WTI", "RBRTE": "Brent"}


@st.cache_data(ttl=3600)
def load_spot(_api_key: str) -> pd.DataFrame:
    params = {
        "api_key": _api_key,
        "frequency": "daily",
        "data[0]": "value",
        "facets[series][]": list(SERIES),
        "sort[0][column]": "period",
        "sort[0][direction]": "desc",
        "length": 5000,
    }
    try:
        r = requests.get(EIA_URL, params=params, timeout=30)
    except requests.RequestException:
        # Do not show the original error: it can contain the URL (and key).
        raise RuntimeError("Could not reach the EIA API.") from None
    if r.status_code != 200:
        raise RuntimeError(f"EIA API returned HTTP {r.status_code}.")
    rows = r.json()["response"]["data"]
    df = pd.DataFrame(rows)
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    df["period"] = pd.to_datetime(df["period"])
    wide = df.pivot(index="period", columns="series", values="value").sort_index()
    return wide.rename(columns=SERIES)


st.title("Commods Dashboard")
st.caption("Crude oil spot prices | Source: U.S. Energy Information Administration (EIA)")

try:
    api_key = st.secrets["EIA_API_KEY"]
except Exception:
    st.error("EIA_API_KEY is missing from Streamlit secrets.")
    st.stop()

try:
    prices = load_spot(api_key)
except RuntimeError as e:
    st.error(str(e))
    st.stop()

prices = prices.dropna()
prices = prices[prices.index >= prices.index.max() - pd.Timedelta(days=365)]
prices["Brent-WTI"] = prices["Brent"] - prices["WTI"]

latest, prev = prices.iloc[-1], prices.iloc[-2]
c1, c2, c3 = st.columns(3)
c1.metric("WTI (Cushing)", f"${latest['WTI']:.2f}", f"{latest['WTI'] - prev['WTI']:+.2f}")
c2.metric("Brent", f"${latest['Brent']:.2f}", f"{latest['Brent'] - prev['Brent']:+.2f}")
c3.metric("Brent-WTI", f"${latest['Brent-WTI']:.2f}", f"{latest['Brent-WTI'] - prev['Brent-WTI']:+.2f}")
st.caption(f"Latest EIA data: {prices.index[-1]:%d %b %Y} ($/bbl). EIA spot prices lag by a day or two.")

fig = go.Figure()
fig.add_scatter(x=prices.index, y=prices["WTI"], name="WTI", line=dict(color="#FFA028"))
fig.add_scatter(x=prices.index, y=prices["Brent"], name="Brent", line=dict(color="#4EC9F0"))
fig.update_layout(template="plotly_dark", height=420, margin=dict(l=0, r=0, t=30, b=0),
                  paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                  title="WTI and Brent spot, last 12 months ($/bbl)", legend=dict(orientation="h"))
st.plotly_chart(fig, width="stretch")

spread = go.Figure()
spread.add_scatter(x=prices.index, y=prices["Brent-WTI"], name="Brent-WTI", line=dict(color="#FFA028"))
spread.update_layout(template="plotly_dark", height=280, margin=dict(l=0, r=0, t=30, b=0),
                     paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                     title="Brent-WTI spread ($/bbl)")
st.plotly_chart(spread, width="stretch")
