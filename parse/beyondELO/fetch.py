from datetime import date as Date
import math
import os
import requests

from parse.utils import date_to_seasons, to_date

BEYOND_ELO_API_URL = "https://public-api.beyondelo.com/v1"


def make_request(endpoint: str, params: dict) -> dict:
    api_key = os.environ.get("BEYOND_ELO_API_KEY")
    if not api_key:
        raise RuntimeError("Set BEYOND_ELO_API_KEY before calling beyondELO API")

    r = requests.get(
        f"{BEYOND_ELO_API_URL}/{endpoint}",
        params=params,
        headers={"X-API-Key": api_key},
        timeout=10,
    )

    r.raise_for_status()
    return r.json()


def fetch(endpoint: str, query_params: dict | None = None,
          number_results: int | None = None, per_page: int = 100) -> tuple[list, dict]:
    query_params = (query_params or {}).copy()

    params = {
        **query_params,
        "page": 1,
        "per_page": per_page,
    }

    body = make_request(endpoint, params)
    results = body["data"]
    meta = body["meta"]

    total = meta["total"]
    if number_results is not None:
        total = min(total, number_results)

    total_pages = math.ceil(total / per_page)

    for page in range(2, total_pages + 1):
        params["page"] = page
        body = make_request(endpoint, params)
        results.extend(body["data"])

    if number_results is not None:
        results = results[:number_results]

    return results, meta


def fetch_competitions() -> list[dict]:
    body = make_request("competitions", {})
    return body["data"]


def fetch_country_clubs(country: str) -> list[dict]:
    clubs, _ = fetch("clubs", {"country": country}, per_page=1000)
    return clubs


def fetch_competition_matches(competition_code: str, start_date: Date | str,
                              end_date: Date | str) -> list[dict]:
    start = to_date(start_date)
    end = to_date(end_date)
    matches: list[dict] = []
    for season in date_to_seasons(start, end):
        season_matches, _ = fetch(
            "matches",
            {"competition": competition_code, "season": season},
            per_page=100,
        )
        for match in season_matches:
            match_date = Date.fromisoformat(match["date"])
            if start <= match_date <= end:
                matches.append(match)
    return matches
