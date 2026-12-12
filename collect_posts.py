"""Collect public posts and profile numbers from Bluesky's public API.

Reads accounts.csv (columns: handle, category) and writes:
  data/raw/accounts_raw.csv         one row per account (followers, posts, ...)
  data/raw/posts_raw.csv            one row per post (text, likes, reposts, ...)
  outputs/tables/00_collection_log.csv   what happened to EVERY listed account
                                         (ok, not found, error), without any post text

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
RETRY_WAITS = (5, 15, 30)   # seconds to wait before retry 1, 2, 3 after a network problem
RAW = Path("data/raw")
LOG_FILE = Path("outputs/tables/00_collection_log.csv")


def get(endpoint, params):
    """Ask the API one question.

    Returns (json_answer, problem_text). On success problem_text is "".
    Network problems (timeout, no internet) and rate limits (HTTP 429) are retried
    up to 3 times with growing waits; nothing here is allowed to crash the script.
    """
    problem = ""
    for attempt in range(len(RETRY_WAITS) + 1):
        try:
            response = requests.get(BASE + endpoint, params=params, timeout=30)
        except requests.exceptions.RequestException as error:      # timeout, DNS, connection reset ...
            problem = f"network problem: {type(error).__name__}"
        else:
            if response.status_code == 200:
                return response.json(), ""
            problem = f"HTTP {response.status_code}: {response.text[:100]}"
            if response.status_code not in (429, 500, 502, 503, 504):
                return None, problem                                # e.g. 400 = profile not found: no point retrying
        if attempt < len(RETRY_WAITS):
            print(f"  {problem} - waiting {RETRY_WAITS[attempt]} s, then trying again")
            time.sleep(RETRY_WAITS[attempt])
    return None, problem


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
    profile, problem = get("app.bsky.actor.getProfile", {"actor": handle})
    if profile is None:
        status = "not found" if problem.startswith("HTTP 400") else "error"
        return None, [], status, problem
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
    posts, cursor, reached_old, note = [], None, False, ""
    while len(posts) < MAX_POSTS and not reached_old:
        params = {"actor": handle, "limit": 100, "filter": "posts_no_replies"}
        if cursor:
            params["cursor"] = cursor
        page, problem = get("app.bsky.feed.getAuthorFeed", params)
        time.sleep(PAUSE)
        if page is None:
            note = "stopped early: " + problem
            break
        if not page.get("feed"):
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
    return account, posts[:MAX_POSTS], ("partial" if note else "ok"), note


def save(all_accounts, all_posts, log):
    """Write the three output files. Called at the end AND if the run is interrupted."""
    RAW.mkdir(parents=True, exist_ok=True)
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(all_accounts).to_csv(RAW / "accounts_raw.csv", index=False)
    pd.DataFrame(all_posts).to_csv(RAW / "posts_raw.csv", index=False)
    pd.DataFrame(log).to_csv(LOG_FILE, index=False)


def main():
    accounts_list = pd.read_csv("accounts.csv")
    collected_at = datetime.now(timezone.utc).isoformat(timespec="seconds")

    all_accounts, all_posts, log = [], [], []
    try:
        for _, row in accounts_list.iterrows():
            handle, category = row["handle"].strip(), row["category"]
            print(f"Collecting {handle} ...")
            account, posts, status, note = collect_account(handle, category, collected_at)
            log.append({"handle": handle, "category": category, "status": status, "posts_collected": len(posts),
                        "followers": account["followers"] if account else None, "note": note,
                        "collected_at": collected_at})
            if account is None:
                print(f"  skipped ({status}: {note})")
                continue
            print(f"  {len(posts)} posts collected, {account['followers']:,} followers")
            all_accounts.append(account)
            all_posts.extend(posts)
            time.sleep(PAUSE)
    finally:
        # runs even if something goes wrong or you press Ctrl+C: what we have is not lost
        save(all_accounts, all_posts, log)

    counts = pd.Series([entry["status"] for entry in log]).value_counts().to_dict()
    print(f"\nDone: {len(all_accounts)} accounts, {len(all_posts)} posts saved in {RAW}")
    print("Account results:", counts, "| log:", LOG_FILE)


if __name__ == "__main__":
    main()
