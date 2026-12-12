import requests

url = "https://public.api.bsky.app/xrpc/app.bsky.actor.getProfile"
response = requests.get(url, params={"actor": "bsky.app"}, timeout=30)
print("Status code:", response.status_code)

data = response.json()
print("Name:", data["displayName"])
print("Followers:", data["followersCount"])
print("Posts:", data["postsCount"])