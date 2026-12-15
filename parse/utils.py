from datetime import date as Date
import os
from pathlib import Path
import re
import unicodedata

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def load_env(path: str | Path | None = None) -> None:
    env_path = Path(path) if path is not None else PROJECT_ROOT / ".env"
    if not env_path.is_file():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            os.environ.setdefault(key, value)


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


def season_to_dates(season: str) -> tuple[Date, Date]:
    cleaned = season.strip().replace("/", "-")
    parts = cleaned.split("-")
    if len(parts) != 2 or not all(p.isdigit() and len(p) == 4 for p in parts):
        raise ValueError(f"Niepoprawny format sezonu {season!r} (oczekiwano np. '2024-2025')")
    start_year, end_year = int(parts[0]), int(parts[1])
    if end_year != start_year + 1:
        raise ValueError(f"Niepoprawny zakres lat w sezonie {season!r}")
    return Date(start_year, 7, 1), Date(end_year, 6, 30)


def slugify(name: str) -> str:
    cleaned = name.replace("ł", "l").replace("Ł", "L")
    normalized = unicodedata.normalize("NFKD", cleaned)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"[^a-z0-9]+", "-", ascii_text).strip("-")
