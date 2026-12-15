from datetime import date as Date, datetime, timezone
from email.utils import parsedate_to_datetime
import math
import os
import time
import requests

from parse.utils import date_to_seasons, load_env, to_date

BEYOND_ELO_API_URL = "https://public-api.beyondelo.com/v1"
RATE_LIMIT_BUFFER_SECONDS = 3.0


def _get_rate_limit_wait(response: requests.Response,
                         buffer_seconds: float = RATE_LIMIT_BUFFER_SECONDS) -> float:
    retry_after = response.headers.get("Retry-After")
    if retry_after:
        try:
            return max(0.0, float(retry_after)) + buffer_seconds
        except ValueError:
            try:
                reset_dt = parsedate_to_datetime(retry_after)
                if reset_dt.tzinfo is None:
                    reset_dt = reset_dt.replace(tzinfo=timezone.utc)
                return max(0.0, (reset_dt - datetime.now(timezone.utc)).total_seconds()) + buffer_seconds
            except (TypeError, ValueError):
                pass

    for header in ("X-RateLimit-Reset-Minute", "X-RateLimit-Reset", "RateLimit-Reset"):
        raw = response.headers.get(header)
        if not raw:
            continue
        try:
            val = float(raw)
        except ValueError:
            continue
        wait = val - time.time() if val > 1_000_000_000 else val
        return max(0.0, wait) + buffer_seconds

    return 60.0 + buffer_seconds


def make_request(endpoint: str, params: dict, max_retries: int = 3,
                 buffer_seconds: float = RATE_LIMIT_BUFFER_SECONDS) -> dict:
    load_env()
    api_key = os.environ.get("BEYOND_ELO_API_KEY")
    if not api_key:
        raise RuntimeError("Set BEYOND_ELO_API_KEY before calling beyondELO API")

    for attempt in range(max_retries + 1):
        r = requests.get(
            f"{BEYOND_ELO_API_URL}/{endpoint}",
            params=params,
            headers={"X-API-Key": api_key},
            timeout=10,
        )

        if r.status_code == 429:
            if r.headers.get("X-RateLimit-Remaining") == "0":
                raise RuntimeError("Wyczerpano dzienny limit zapytan beyondELO API (X-RateLimit-Remaining=0)")
            if attempt < max_retries:
                wait_seconds = _get_rate_limit_wait(r, buffer_seconds=buffer_seconds)
                print(
                    f"[beyondelo] Limit minutowy (429) dla '{endpoint}' — "
                    f"czekam {wait_seconds:.1f}s (proba {attempt + 1}/{max_retries})..."
                )
                time.sleep(wait_seconds)
                continue

        r.raise_for_status()
        return r.json()

    raise RuntimeError(f"Nie udalo sie wykonac requestu '{endpoint}' po {max_retries} probach")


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
