from datetime import date as Date, timedelta

from sqlalchemy.orm import Session

from db.schemes import Competition, Country, Match, ProviderTeam, Team
from parse import db
from parse.beyondELO.fetch import (
    fetch_competition_matches,
    fetch_competitions,
    fetch_country_clubs,
)
from parse.utils import to_date

PROVIDER = "beyondelo"
DEFAULT_SEASON_START = Date(2025, 7, 1)
DEFAULT_SEASON_END = Date(2026, 6, 30)


def _find_competition(competitions: list[dict], league: str) -> dict:
    needle = league.strip().lower()
    for comp in competitions:
        if comp["code"].lower() == needle or comp["name"].lower() == needle:
            return comp
    raise ValueError(f"Competition {league!r} not found in beyondELO")


def parse_competition(session: Session, provider_id: int,
                      dict_comp: dict) -> tuple[Competition, Country | None]:
    country = (
        db.get_or_create_country(session, dict_comp["country"])
        if dict_comp.get("country")
        else None
    )
    competition = db.get_or_create_competition(session, dict_comp["name"], dict_comp["tier"])
    db.get_or_create_provider_competition(
        session, dict_comp["code"], provider_id, competition.id, dict_comp["name"],
    )
    return competition, country


def parse_clubs(session: Session, provider_id: int,
                dict_clubs: list[dict]) -> dict[str, str]:
    name_to_slug: dict[str, str] = {}
    for dict_club in dict_clubs:
        country = db.get_or_create_country(session, dict_club["country"])
        if dict_club.get("country_code"):
            db.get_or_create_provider_country(
                session, dict_club["country_code"], provider_id, country.id, dict_club["country"],
            )
        team = db.get_or_create_team(session, dict_club["name"], country.id)
        provider_team = ProviderTeam(
            external_id=dict_club["slug"],
            fk_elo_provider=provider_id,
            fk_team_id=team.id,
            external_name=dict_club["name"],
        )
        db.create_provider_team(session, provider_team)
        name_to_slug[dict_club["name"]] = dict_club["slug"]
    return name_to_slug


def _resolve_team_id(session: Session, provider_id: int, team_name: str,
                     name_to_slug: dict[str, str], fallback_country_id: int | None) -> int:
    slug = name_to_slug.get(team_name)
    if slug is not None:
        provider_team = db.get_provider_team(session, slug, provider_id)
        if provider_team is not None:
            return provider_team.fk_team_id

    provider_team = db.get_provider_team_by_external_name(session, team_name, provider_id)
    if provider_team is not None:
        return provider_team.fk_team_id

    team = db.get_team_by_name(session, team_name)
    if team is not None:
        return team.id

    if fallback_country_id is None:
        raise ValueError(f"Team {team_name!r} not found in database")
    return db.get_or_create_team(session, team_name, fallback_country_id).id


def parse_matches(session: Session, provider_id: int, dict_matches: list[dict],
                  name_to_slug: dict[str, str], competition_id: int | None = None,
                  fallback_country_id: int | None = None) -> list[Match]:
    matches: list[Match] = []
    for dict_match in dict_matches:
        match_date = Date.fromisoformat(dict_match["date"])
        next_date = match_date + timedelta(days=1)

        home_team_id = _resolve_team_id(
            session, provider_id, dict_match["home"], name_to_slug, fallback_country_id,
        )
        away_team_id = _resolve_team_id(
            session, provider_id, dict_match["away"], name_to_slug, fallback_country_id,
        )

        match = db.get_or_create_match(
            session,
            fk_home_team=home_team_id,
            fk_away_team=away_team_id,
            date=match_date,
            fk_competition=competition_id,
            home_goals=dict_match.get("home_score"),
            away_goals=dict_match.get("away_score"),
        )

        if dict_match.get("home_elo_before") is not None:
            db.get_or_create_team_elo(
                session, home_team_id, provider_id, match_date,
                float(dict_match["home_elo_before"]), overwrite=True,
            )
        if dict_match.get("away_elo_before") is not None:
            db.get_or_create_team_elo(
                session, away_team_id, provider_id, match_date,
                float(dict_match["away_elo_before"]), overwrite=True,
            )
        if dict_match.get("home_elo_after") is not None:
            db.get_or_create_team_elo(
                session, home_team_id, provider_id, next_date,
                float(dict_match["home_elo_after"]), overwrite=False,
            )
        if dict_match.get("away_elo_after") is not None:
            db.get_or_create_team_elo(
                session, away_team_id, provider_id, next_date,
                float(dict_match["away_elo_after"]), overwrite=False,
            )

        matches.append(match)
    return matches


def parse(leagues: str | list[str], start_date: Date | str = DEFAULT_SEASON_START,
          end_date: Date | str = DEFAULT_SEASON_END) -> None:
    league_list = [leagues] if isinstance(leagues, str) else list(leagues)
    start = to_date(start_date)
    end = to_date(end_date)

    # 1. Jednorazowy request listy rozgrywek
    all_competitions = fetch_competitions()

    with db.get_session() as session:
        with session.begin():
            provider = db.get_or_create_elo_provider(session, PROVIDER)

            for league in league_list:
                dict_comp = _find_competition(all_competitions, league)
                dict_clubs = fetch_country_clubs(dict_comp["country"]) if dict_comp.get("country") else []
                dict_matches = fetch_competition_matches(dict_comp["code"], start, end)

                competition, country = parse_competition(session, provider.id, dict_comp)
                name_to_slug = parse_clubs(session, provider.id, dict_clubs)
                matches = parse_matches(
                    session,
                    provider.id,
                    dict_matches,
                    name_to_slug,
                    competition_id=competition.id,
                    fallback_country_id=country.id if country is not None else None,
                )
                print(f"[beyondelo] {competition.name} ({start}..{end}): mecze={len(matches)}")