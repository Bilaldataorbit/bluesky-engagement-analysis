"""Streamlit dashboard: what earns engagement on Bluesky?

The app reads only the small summary tables in outputs/tables.
It never reads the raw or cleaned posts, so no post text is published.
"""
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

TABLES = Path(__file__).resolve().parent.parent / "outputs" / "tables"
COLORS = {"data": "#1B7F4B", "ai": "#8E5BB5", "tech": "#4C72B0", "news": "#E08A1E", "platform": "#888888"}

st.set_page_config(page_title="Bluesky engagement", page_icon="📊", layout="wide")


@st.cache_data
def load(name):
    return pd.read_csv(TABLES / name)


accounts = load("02_account_summary.csv")
category = load("02_category_summary.csv")
media = load("02_media_type.csv")
within = load("02_media_within_account.csv")
length = load("02_text_length.csv")
hour = load("02_hour_block.csv")
weekday = load("02_weekday.csv")
age = load("01_likes_by_post_age.csv")
coverage = load("01_account_coverage.csv")
log = load("cleaning_log.csv")


def interval_bar(table, label, title, order=None):
    t = table.dropna(subset=["median"]).copy()
    if order:
        t[label] = pd.Categorical(t[label], categories=order, ordered=True)
        t = t.sort_values(label)
    fig = go.Figure(go.Bar(
        x=t[label].astype(str), y=t["median"], marker_color="#4C72B0",
        error_y=dict(type="data", symmetric=False, array=t["high"] - t["median"], arrayminus=t["median"] - t["low"]),
        customdata=t["n"], hovertemplate="%{x}<br>median %{y:.2f}x<br>n = %{customdata:,}<extra></extra>"))
    fig.add_hline(y=1, line_dash="dash", line_color="black")
    fig.update_layout(title=title, yaxis_title="Likes vs the account's usual post (1.0 = normal)",
                      xaxis_title="", height=400, margin=dict(t=60, b=20))
    return fig


st.title("What earns engagement on Bluesky?")
st.caption("17 data, tech and news accounts, 7,759 public posts at least 2 days old. "
           "Likes were counted once, on one day (a snapshot).")

tab1, tab2, tab3, tab5, tab4 = st.tabs(["Accounts", "Post format", "Timing and length", "Deeper checks", "Method and limits"])

with tab1:
    st.subheader("Big accounts get more likes, but small ones get more reaction for their size")
    cats = st.multiselect("Categories", sorted(accounts["category"].unique()), default=sorted(accounts["category"].unique()))
    a = accounts[accounts["category"].isin(cats)]
    c1, c2 = st.columns(2)
    with c1:
        fig = px.scatter(a, x="followers", y="median_likes", color="category", color_discrete_map=COLORS,
                         hover_name="handle", log_x=True, log_y=True, size_max=14,
                         labels={"followers": "Followers (log)", "median_likes": "Median likes per post (log)"},
                         title="Followers vs likes")
        fig.update_traces(marker=dict(size=11))
        fig.update_layout(height=420, margin=dict(t=60))
        st.plotly_chart(fig, width="stretch")
    with c2:
        t = a.sort_values("likes_per_1000_followers")
        fig = px.bar(t, x="likes_per_1000_followers", y="handle", color="category", color_discrete_map=COLORS,
                     orientation="h", title="Median likes per post, per 1,000 followers",
                     labels={"likes_per_1000_followers": "Likes per 1,000 followers", "handle": ""})
        fig.update_layout(height=420, margin=dict(t=60))
        st.plotly_chart(fig, width="stretch")
    st.caption("Spearman correlation between followers and median likes: 0.68 across 17 accounts (a rough guide only).")
    st.dataframe(a[["handle", "category", "posts", "followers", "median_likes", "median_reposts", "median_replies",
                    "likes_per_1000_followers"]].round(2), hide_index=True, width="stretch")
    st.markdown("**Categories** (one account is one data point, so data has 4 accounts and ai has 1):")
    st.dataframe(category.round(2), hide_index=True, width="stretch")

with tab2:
    st.subheader("Video and image posts may do a little better than plain link posts")
    st.plotly_chart(interval_bar(media, "media_group", "Median likes relative to the account's usual post, by format"),
                    width="stretch")
    st.caption("Bars show the median, whiskers the cluster-bootstrap 95% interval (whole accounts are redrawn, because posts of one account are related). Groups under 30 posts or from fewer than 5 accounts are hidden. The lower ends reach 1.0, so the evidence is weak to moderate.")
    st.markdown("**Same-account check:** in how many accounts does a format beat that account's own link posts?")
    s = (within.groupby("format").agg(accounts_compared=("handle", "nunique"), accounts_format_higher=("format_higher", "sum"))
         .reset_index())
    st.dataframe(s, hide_index=True, width="stretch")
    st.caption("Quote posts and text-only posts could be compared in just one account each, so ignore those two rows.")

with tab3:
    st.subheader("Timing and length: small differences")
    c1, c2 = st.columns(2)
    with c1:
        st.plotly_chart(interval_bar(hour, "hour_block", "By hour of posting (UTC)", sorted(hour["hour_block"])),
                        width="stretch")
    with c2:
        days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        st.plotly_chart(interval_bar(weekday, "weekday", "By weekday", days), width="stretch")
    st.plotly_chart(interval_bar(length, "text_len_group", "By text length",
                                 ["No text", "1-79 characters", "80-159 characters", "160+ characters"]),
                    width="stretch")
    st.caption("Text length and likes: Spearman 0.06, almost no relationship. Times are UTC and followers live in many "
               "time zones, so treat timing as a weak signal.")

with tab5:
    st.subheader("Do the results hold up?")
    rob = load("03_robustness_age_cutoff.csv")
    fig = px.line(rob, x="cutoff_days", y="median", color="format", markers=True,
                  title="Format result with different minimum post ages",
                  labels={"cutoff_days": "Minimum post age (days)", "median": "Median likes vs usual"})
    fig.add_hline(y=1, line_dash="dash", line_color="black")
    fig.update_layout(height=380, margin=dict(t=60))
    st.plotly_chart(fig, width="stretch")
    st.caption("Image and video medians stay above link posts at every cut-off, so the result does not depend on my 2-day rule. The intervals touch 1.0, so the evidence stays weak to moderate.")

    c1, c2 = st.columns(2)
    with c1:
        conc = load("03_like_concentration.csv").sort_values("top10")
        fig = px.bar(conc, x="top10", y="handle", color="category", color_discrete_map=COLORS, orientation="h",
                     title="Share of likes from an account's top 10% of posts", labels={"top10": "Share of likes", "handle": ""})
        fig.add_vline(x=0.10, line_dash="dash", line_color="black")
        fig.update_layout(height=450, margin=dict(t=60))
        st.plotly_chart(fig, width="stretch")
    with c2:
        freq = load("03_posting_frequency.csv")
        fig = px.scatter(freq, x="posts_per_day", y="likes_per_1000_followers", color="category", color_discrete_map=COLORS,
                         hover_name="handle", log_x=True, log_y=True, title="Posting often vs reaction per post",
                         labels={"posts_per_day": "Posts per day (log)", "likes_per_1000_followers": "Likes per 1,000 followers (log)"})
        fig.update_traces(marker=dict(size=11))
        fig.update_layout(height=450, margin=dict(t=60))
        st.plotly_chart(fig, width="stretch")
    st.caption("Engagement is concentrated in few posts, which is why medians are used. Accounts that post more get less reaction "
               "per post (Spearman -0.72, 17 accounts); this is a pattern, not proof that posting less helps.")

    st.subheader("Model: what matters once the account is held fixed?")
    coefs = load("04_model_coefficients.csv").rename(columns={load("04_model_coefficients.csv").columns[0]: "factor"})
    coefs = coefs.sort_values("coef_pct")
    colors = ["#1B7F4B" if lo > 0 else "#C0392B" if hi < 0 else "#888888" for lo, hi in zip(coefs["low_pct"], coefs["high_pct"])]
    fig = go.Figure(go.Scatter(x=coefs["coef_pct"], y=coefs["factor"], mode="markers", marker=dict(color=colors, size=9),
                               error_x=dict(type="data", symmetric=False, array=coefs["high_pct"] - coefs["coef_pct"],
                                            arrayminus=coefs["coef_pct"] - coefs["low_pct"], color="#555")))
    fig.add_vline(x=0, line_color="black")
    fig.update_layout(title="Change in likes (%), same account, other factors held fixed", height=560, margin=dict(t=60),
                      xaxis_title="% change vs baseline (link post, 00-03 UTC)")
    st.plotly_chart(fig, width="stretch")
    r2 = load("04_r_squared.csv")
    auc = load("04_cv_auc.csv")
    m1, m2 = st.columns(2)
    m1.metric("R-squared, factors only", f"{r2.loc[2, 'r_squared']:.2f}")
    m2.metric("AUC for unseen accounts", f"{auc['auc'].mean():.2f}")
    st.caption("The factors explain only about 3% of the differences between posts, and predict a top-25% post only slightly "
               "better than a coin flip (AUC 0.50). Format helps a little; the topic of the day, which is not measured, matters more. "
               "Intervals are cluster-robust but there are only 17 accounts, so they are approximate. The weekend effect may reflect quiet news days and should be read with care.")

with tab4:
    st.subheader("How the data were collected and cleaned")
    st.markdown("""
- Public posts were read from Bluesky's open API (no login, no key). Up to 1,000 posts per account from the last 180 days.
- Replies and reposts by others were skipped. Only posts written by the account itself are kept.
- A post must be **at least 2 days old**, and an account needs **at least 20** such posts.
- Most comparisons divide a post's likes by the median likes of the **same account**, so big and small accounts can share one chart.
- Intervals are cluster-bootstrap 95% intervals (1,000 resamples of whole accounts, because posts of one account are related). Groups under 30 posts or from fewer than 5 accounts are not interpreted.
""")
    st.markdown("**Cleaning log**")
    st.dataframe(log, hide_index=True, width="stretch")
    status_file = TABLES / "01_accounts_status.csv"
    if status_file.exists():
        st.markdown("**Every account I tried, and what happened to it**")
        st.dataframe(pd.read_csv(status_file), hide_index=True, width="stretch")
    st.markdown("**How far back each account reaches** (busy news accounts hit the 1,000-post cap within days):")
    st.dataframe(coverage.round(1), hide_index=True, width="stretch")
    st.subheader("Limits")
    st.markdown("""
1. One snapshot, not a trend.
2. 17 accounts that I chose, not all of Bluesky and not a random sample.
3. News and tech outlets dominate the post count.
4. Data (4 accounts) and AI (1 account) are very small groups.
5. Patterns, not causes.
6. I found no Pakistani news or tech accounts on Bluesky, so this project cannot compare Pakistan with the world.
7. Some accounts are automated link feeds.
""")

st.divider()
st.caption("Data: public posts from the Bluesky API. Only aggregated tables are shown; no post text is published.")
