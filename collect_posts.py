"""Collect public posts and profile numbers from Bluesky's public API.

Reads accounts.csv (columns: handle, category) and writes two raw files:
  data/raw/accounts_raw.csv  one row per account (followers, posts, ...)
  data/raw/posts_raw.csv     one row per post (text, likes, reposts, ...)

No key or login is needed for these public endpoints.
"""
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import requests

BASE = "https://public.api.bsky.app/xrpc/"
MAX_POSTS = 1000     # most posts to keep per account
MAX_AGE_DAYS = 180   # ignore posts older than this many days
PAUSE = 0.3          # seconds to wait between requests (be polite to the server)
RAW = Path("data/raw")


def get(endpoint, params):
    """Ask the API one question. Returns the JSON answer, or None if it failed."""
    for attempt in range(2):
        response = requests.get(BASE + endpoint, params=params, timeout=30)
        if response.status_code == 200:
            return response.json()
        if response.status_code == 429 and attempt == 0:   # "too many requests": wait, retry once
            print("  rate limit reached, waiting 30 seconds ...")
            time.sleep(30)
            continue
        print("  problem:", response.status_code, response.text[:150])
        return None
    return None


def media_type(post):
    """What is attached to the post: images, video, link, quote, or nothing."""
    embed = post.get("embed")
    if not embed:
        return "none"
    kind = embed.get("$type", "").split(".")[-1].split("#")[0]   # e.g. 'images', 'video', 'external'
    return kind or "none"


def is_recent(created_at, cutoff):
    """True if the post is newer than the cutoff. Unreadable dates are kept."""
    try:
        return pd.to_datetime(created_at, utc=True, format="ISO8601") >= cutoff
    except (ValueError, TypeError):
        return True


def collect_account(handle, category, collected_at):
    profile = get("app.bsky.actor.getProfile", {"actor": handle})
    if profile is None:
        return None, []
    account = {
        "handle": profile["handle"],
        "category": category,
        "display_name": profile.get("displayName", ""),
        "followers": profile.get("followersCount"),
        "following": profile.get("followsCount"),
        "posts_total": profile.get("postsCount"),
        "account_created_at": profile.get("createdAt"),
        "collected_at": collected_at,
    }

    cutoff = pd.Timestamp(datetime.now(timezone.utc) - timedelta(days=MAX_AGE_DAYS))
    posts, cursor, reached_old = [], None, False
    while len(posts) < MAX_POSTS and not reached_old:
        params = {"actor": handle, "limit": 100, "filter": "posts_no_replies"}
        if cursor:
            params["cursor"] = cursor
        page = get("app.bsky.feed.getAuthorFeed", params)
        time.sleep(PAUSE)
        if page is None or not page.get("feed"):
            break
        for item in page["feed"]:
            if "reason" in item:                      # a repost of someone else's post: skip
                continue
            post = item["post"]
            if post["author"]["handle"] != profile["handle"]:
                continue
            record = post["record"]
            if not is_recent(record.get("createdAt"), cutoff):   # feed is newest first: we can stop
                reached_old = True
                break
            posts.append({
                "uri": post["uri"],
                "handle": profile["handle"],
                "category": category,
                "created_at": record.get("createdAt"),
                "text": record.get("text", ""),
                "langs": ",".join(record.get("langs", [])),
                "media_type": media_type(post),
                "likes": post.get("likeCount", 0),
                "reposts": post.get("repostCount", 0),
                "replies": post.get("replyCount", 0),
                "quotes": post.get("quoteCount", 0),
                "collected_at": collected_at,
            })
        cursor = page.get("cursor")
        if not cursor:
            break
    return account, posts[:MAX_POSTS]


def main():
    accounts_list = pd.read_csv("accounts.csv")
    collected_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    RAW.mkdir(parents=True, exist_ok=True)

    all_accounts, all_posts = [], []
    for _, row in accounts_list.iterrows():
        handle, category = row["handle"].strip(), row["category"]
        print(f"Collecting {handle} ...")
        account, posts = collect_account(handle, category, collected_at)
        if account is None:
            print("  skipped (could not read this account)")
            continue
        print(f"  {len(posts)} posts collected, {account['followers']:,} followers")
        all_accounts.append(account)
        all_posts.extend(posts)
        time.sleep(PAUSE)

    pd.DataFrame(all_accounts).to_csv(RAW / "accounts_raw.csv", index=False)
    pd.DataFrame(all_posts).to_csv(RAW / "posts_raw.csv", index=False)
    print(f"\nDone: {len(all_accounts)} accounts, {len(all_posts)} posts saved in {RAW}")


if __name__ == "__main__":
    main()
