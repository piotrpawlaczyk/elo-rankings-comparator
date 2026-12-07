from datetime import date as Date
import re
import unicodedata


def to_date(value: Date | str) -> Date:
    return Date.fromisoformat(value) if isinstance(value, str) else value


def date_to_seasons(start_date: Date | str, end_date: Date | str) -> list[str]:
    start = to_date(start_date)
    end = to_date(end_date)
    if start > end:
        raise ValueError("start_date cannot be after end_date")

    start_year = start.year - 1 if start.month <= 6 else start.year
    end_year = end.year if end.month >= 7 else end.year - 1
    return [f"{year}-{year + 1}" for year in range(start_year, end_year + 1)]


def slugify(name: str) -> str:
    cleaned = name.replace("ł", "l").replace("Ł", "L")
    normalized = unicodedata.normalize("NFKD", cleaned)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"[^a-z0-9]+", "-", ascii_text).strip("-")
