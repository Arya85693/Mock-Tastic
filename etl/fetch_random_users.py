"""Extract: sample users from randomuser.me.

The 'seed' parameter makes randomuser return the same people every time,
so the data set is repeatable.

Output: data/raw_downloads/randomuser.json
Run:    python fetch_random_users.py
"""

from __future__ import annotations

from helpers.http_cache import fetch
from helpers.settings import DOWNLOADS_DIR

NUMBER_OF_USERS = 60
URL = "https://randomuser.me/api/"


def main() -> None:
    data = fetch(
        URL,
        params={"results": NUMBER_OF_USERS, "nat": "us", "inc": "login,email,name,registered", "seed": "mocktastic"},
        cache_file=DOWNLOADS_DIR / "randomuser.json",
    )
    print(f"randomuser.me: {len(data.get('results', []))} users saved to data/raw_downloads/randomuser.json")


if __name__ == "__main__":
    main()
