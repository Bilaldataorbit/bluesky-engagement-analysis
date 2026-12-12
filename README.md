# What earns engagement on Bluesky? Data, tech and news accounts

A Python project that collects public posts from Bluesky's open API and asks one question: **which kinds of posts get more likes, and how much of that can format, timing and wording explain?**

**Live dashboard:** https://bluesky-engagement-analysis-9qthazptbgrig5zpvmfr55.streamlit.app/

## Why Bluesky

This project started as a Social Media Analytics assignment on collecting data through APIs (Twitter, Facebook). I checked both:

- **X (Twitter):** the free API tier no longer exists; reading posts is paid per post.
- **Facebook:** reading public posts of Pages I do not manage needs Meta App Review and Business Verification.
- **Bluesky:** a public API that needs **no key, no login and no card**. I used that.

The API key and password rules of this course are respected by design: there is nothing secret in this repository.

## Key findings

All numbers come from 7,759 posts (at least 2 days old) of 17 accounts. Intervals are **cluster-bootstrap** intervals: whole accounts are redrawn, because posts of one account are related. "Likes vs usual" means a post's likes divided by the median likes of the **same account**, so big and small accounts can be compared. 1.0 is a normal post.

1. **Video and image posts may do a little better than link posts, but the evidence is weak to moderate.** Median likes vs usual: video 1.27x (interval 1.00 to 1.90), image 1.18x (1.00 to 1.24), link 1.00x. Inside the same account, image beat link posts in 8 of 9 accounts, video in 4 of 5. The medians keep the same order if I change the minimum post age to 1, 3 or 5 days, but the lower ends of the intervals touch 1.00. Quote posts and text-only posts come from too few accounts to say anything.
2. **Small accounts get more reaction for their size.** Hadley Wickham (about 15,000 followers) gets 2.7 median likes per 1,000 followers, Reuters 0.02. Followers and median likes are correlated (Spearman 0.68), but per follower the order flips.
3. **Accounts that post more get less reaction per post** (Spearman -0.72 across 17 accounts). This is a pattern, not proof that posting less helps; newsrooms post hundreds of times a day to a broad audience.
4. **A few posts carry each account.** The top 10% of posts hold a median of 38% of an account's likes.
5. **Wording matters little.** Posts with a question mark did slightly worse (median 0.87x, interval 0.75 to 1.00; -20% in the model). Hashtags, emoji and mentions made no clear difference.
6. **All these factors together explain very little.** In a model with one dummy per account, format, time of day, weekend and wording explain about 3% of the differences between posts, and predict a top-25% post for an unseen account only slightly better than a coin flip (AUC 0.56). The topic of the day, which I did not measure, probably matters more.

## Charts

![Format](outputs/figures/02_media_type.png)
![Followers vs likes](outputs/figures/02_followers_vs_likes.png)
![Robustness](outputs/figures/03_robustness_age_cutoff.png)
![Model](outputs/figures/04_model_coefficients.png)

## How it works

| Step | File | What it does |
|---|---|---|
| 1 | `collect_posts.py` | Reads `accounts.csv`, gets each profile and up to 1,000 posts from the last 180 days (replies and reposts of others are skipped). Retries after network problems, never loses data already collected, and writes the result for every account to `outputs/tables/00_collection_log.csv` (from the next run on). Raw files go to `data/raw/`. |
| 2 | `notebooks/01_data_cleaning.ipynb` | Fixes dates, text and media types, adds features, flags too-new posts and small accounts, writes a cleaning log and a table of every account I tried (`outputs/tables/01_accounts_status.csv`). |
| 3 | `notebooks/02_engagement_analysis.ipynb` | Accounts, followers, categories, format, text length, timing, with cluster-bootstrap intervals. |
| 4 | `notebooks/03_deeper_checks.ipynb` | Robustness to the 2-day rule, concentration of likes, posting frequency, wording features, reposts. |
| 5 | `notebooks/04_model.ipynb` | Regression with account fixed effects, R-squared, cross-validated AUC on unseen accounts. |
| 6 | `app/streamlit_app.py` | Dashboard reading only `outputs/tables`. |

## Method in short

- **Fair comparison:** likes are divided by the account's own median, so a post is compared with its own account.
- **Snapshot fix:** likes grow after posting, so only posts at least 2 days old are used, and accounts need at least 20 such posts (2 accounts were dropped for this).
- **Medians and cluster-bootstrap intervals:** 1,000 resamples of whole accounts, seed 42. A group is only interpreted with at least 30 posts from at least 5 accounts.
- **Accounts I tried:** 28 handles in `accounts.csv`; 19 exist on Bluesky, 9 do not (several Pakistani news outlets among them). Two of the 19 (Kaggle, Anthropic) had under 20 usable posts, so 17 were analysed. See `outputs/tables/01_accounts_status.csv`.
- **Dates:** parsed with `format="ISO8601"`, because Bluesky sends two date shapes and a default parser silently turns one of them into missing values.

## Limitations (please read)

1. **One snapshot**, collected on 11 December 2026. This is not a trend.
2. **17 accounts that I chose**, not all of Bluesky and not a random sample.
3. **News and tech outlets dominate** the post count. Data has 4 accounts and AI has 1, so no category claims are made for "data people on Bluesky".
4. **Busy accounts cover days, quiet accounts cover months** (1,000-post cap). Within-account measures reduce but do not remove this.
5. **Patterns, not causes.** I do not know if images cause more likes or are used for stronger stories.
6. **No Pakistani accounts.** I searched for Pakistani news and tech accounts on Bluesky and found none, so this project cannot compare Pakistan with the rest of the world.
7. **The model is weak by design of the data**: topic, news events and reposts by big accounts are missing. Its intervals are cluster-robust, but with only 17 accounts they are still approximate.

## Data and privacy

Data are public posts read from the Bluesky API. **Raw and cleaned post files are not published** (`data/` is git-ignored). Only aggregated tables and charts are in `outputs/`; no post text is shown. No keys or passwords are used or stored.

## Run it yourself

```bash
pip install -r requirements.txt
python collect_posts.py          # creates data/raw/ (takes a few minutes)
# run notebooks 01 to 04 in order
streamlit run app/streamlit_app.py
```

## Tools

Python, pandas, NumPy, SciPy, statsmodels, scikit-learn, Matplotlib, Plotly, Streamlit.

---
Author: Bilal Raza · [GitHub](https://github.com/Bilaldataorbit)
