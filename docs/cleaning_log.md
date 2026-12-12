# Cleaning log

Every change made to the raw Bluesky data, in order.

| Step | Rows affected | What was done |
|---|---:|---|
| strip spaces | 1 | removed leading/trailing spaces in 'display_name' |
| duplicates | 0 | dropped repeated posts (same uri) |
| dates | 0 | all dates parsed (none dropped) |
| negative age | 1 | age below zero set to 0 (clock difference of a few seconds) |
| hidden line separators | 0 | replaced U+2028 / U+2029 by a space in the text |
| empty text | 637 | kept; has_text = False (picture or link only posts) |
| language tag | 7,026 | no language tag given by the author; kept, lang_known = False |
| media type | 0 | media types we do not know are labelled 'Other' |
| too new | 947 | flagged eligible = False (younger than 2 days) |
| small accounts | 2 | accounts with fewer than 20 usable posts are left out of comparisons: kaggle.com, anthropic.com |
| accounts tried | 28 | 17 analysed; 9 not found on Bluesky; 2 too few usable posts (under 20) |
