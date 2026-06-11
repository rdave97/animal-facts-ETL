import json
import random
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(
    page_title="Meowfacts Explorer",
    page_icon="🐱",
    layout="wide",
    initial_sidebar_state="expanded",
)

SCRIPT_DIR = Path(__file__).resolve().parent


@st.cache_data
def load_data():
    snapshots = sorted(SCRIPT_DIR.glob("meowfacts_*.json"), reverse=True)
    if not snapshots:
        st.error("No meowfacts_*.json found. Run fetch_meowfacts.py first.")
        st.stop()
    raw = json.loads(snapshots[0].read_text(encoding="utf-8"))
    return pd.DataFrame(raw["facts"]), raw["metadata"]


df, metadata = load_data()

# Sidebar
with st.sidebar:
    st.title("🐱 Meowfacts")
    st.caption(f"Last updated: {metadata['generated_at'][:10]}")
    st.divider()
    language_options = ["All languages"] + sorted(df["language_full_name"].unique())
    selected_language = st.selectbox("Language", language_options)
    search_query = st.text_input("Search", placeholder="e.g. sleep, Egypt, teeth")
    st.divider()
    st.caption(f"[Source repo]({metadata['source_repo']})")

# Filtered view
filtered = df.copy()
if selected_language != "All languages":
    filtered = filtered[filtered["language_full_name"] == selected_language]
if search_query.strip():
    filtered = filtered[filtered["text"].str.contains(search_query.strip(), case=False, na=False)]

# Header
st.title("Meowfacts Explorer")

# Metrics
c1, c2, c3, c4 = st.columns(4)
c1.metric("Total Facts", f"{metadata['total_facts']:,}")
c2.metric("Languages", metadata["total_languages"])
top = max(metadata["languages"], key=lambda l: l["fact_count"])
c3.metric("Most Facts", top["name"].title(), f"{top['fact_count']} facts")
c4.metric("Avg per Language", round(metadata["total_facts"] / metadata["total_languages"]))

st.divider()

# Charts
chart_col, stats_col = st.columns([3, 2])

with chart_col:
    st.subheader("Facts by Language")
    lang_df = (
        df.groupby("language_full_name").size()
        .reset_index(name="Facts")
        .sort_values("Facts", ascending=True)
    )
    fig = px.bar(
        lang_df, x="Facts", y="language_full_name", orientation="h",
        color="Facts", color_continuous_scale="Blues",
        labels={"language_full_name": ""},
    )
    fig.update_layout(
        showlegend=False, coloraxis_showscale=False,
        margin=dict(l=0, r=20, t=10, b=0), height=430,
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
    )
    fig.update_xaxes(gridcolor="rgba(128,128,128,0.15)")
    fig.update_yaxes(gridcolor="rgba(0,0,0,0)")
    st.plotly_chart(fig, use_container_width=True)

with stats_col:
    st.subheader("Coverage")
    max_count = max(l["fact_count"] for l in metadata["languages"])
    for lang in sorted(metadata["languages"], key=lambda l: l["fact_count"], reverse=True):
        st.markdown(f"**{lang['name'].title()}** &nbsp; `{lang['fact_count']}`")
        st.progress(lang["fact_count"] / max_count)

st.divider()

# Spotlight
header_col, btn_col = st.columns([6, 1])
header_col.subheader("Fact Spotlight")

if btn_col.button("🎲 Shuffle", use_container_width=True) or "spotlight" not in st.session_state:
    pool = filtered if len(filtered) else df
    st.session_state.spotlight = pool.sample(1).iloc[0].to_dict()

spot = st.session_state.spotlight
st.info(f"**{spot['language_full_name']}** &nbsp;·&nbsp; #{spot['fact_index']}\n\n{spot['text']}")

st.divider()

# Facts table
st.markdown(
    f"### All Facts &nbsp; <small style='color:gray'>{len(filtered):,} shown</small>",
    unsafe_allow_html=True,
)
st.dataframe(
    filtered[["id", "language_full_name", "fact_index", "text"]].reset_index(drop=True),
    use_container_width=True,
    height=430,
    column_config={
        "id":                 st.column_config.TextColumn("ID", width="small"),
        "language_full_name": st.column_config.TextColumn("Language", width="medium"),
        "fact_index":         st.column_config.NumberColumn("#", width="small"),
        "text":               st.column_config.TextColumn("Fact", width="large"),
    },
    hide_index=True,
)
