from datetime import date as Date
import os
from typing import Any

from sqlalchemy import create_engine, func, or_, select
from sqlalchemy.orm import Session

from db.schemes import (
    Base,
    Competition,
    Country,
    EloProvider,
    Match,
    ProviderCompetition,
    ProviderCountry,
    ProviderTeam,
    Team,
    TeamElo,
)
from parse.utils import load_env


def get_session() -> Session:
    load_env()
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise RuntimeError("Set DATABASE_URL before running the parser")
    return Session(create_engine(database_url))


def get_or_create[T: Base](session: Session, model: type[T], lookup: dict[str, Any],
                           defaults: dict[str, Any] | None = None) -> T:
    instance = session.scalar(select(model).filter_by(**lookup))
    if instance is not None:
        return instance

    instance = model(**lookup, **(defaults or {}))
    session.add(instance)
    session.flush()
    return instance


def get_or_create_elo_provider(session: Session, name: str) -> EloProvider:
    return get_or_create( session, EloProvider, lookup={EloProvider.name.key: name})


def get_or_create_country(session: Session, name: str) -> Country:
    return get_or_create(session, Country, lookup={Country.name.key: name})


def get_provider_country(session: Session, external_id: str,
                         fk_elo_provider: int) -> ProviderCountry | None:
    return session.get(ProviderCountry, (external_id, fk_elo_provider))


def find_country_id_by_external_id(session: Session, external_id: str) -> int | None:
    stmt = select(ProviderCountry.fk_country_id).where(
        ProviderCountry.external_id == external_id
    )
    return session.scalars(stmt).first()


def get_or_create_provider_country(session: Session, external_id: str, fk_elo_provider: int,
                                   fk_country_id: int, external_name: str) -> ProviderCountry:
    provider_country = get_or_create(
        session,
        ProviderCountry,
        lookup={
            ProviderCountry.external_id.key: external_id,
            ProviderCountry.fk_elo_provider.key: fk_elo_provider,
        },
        defaults={
            ProviderCountry.fk_country_id.key: fk_country_id,
            ProviderCountry.external_name.key: external_name,
        },
    )
    if provider_country.fk_country_id != fk_country_id:
        raise ValueError(
            f"Provider country {external_id!r} is already mapped to another country"
        )
    if provider_country.external_name != external_name:
        provider_country.external_name = external_name
        session.flush()
    return provider_country


def get_team_by_name(session: Session, name: str) -> Team | None:
    return session.scalar(select(Team).where(Team.name == name))


def get_teams_by_country(session: Session, fk_country: int) -> list[Team]:
    stmt = select(Team).where(Team.fk_country == fk_country).order_by(Team.name)
    return list(session.scalars(stmt).all())


def find_team_id_by_external_id(session: Session, external_id: str,
                                fk_country: int | None = None) -> int | None:
    stmt = select(ProviderTeam.fk_team_id).where(ProviderTeam.external_id == external_id)
    if fk_country is not None:
        stmt = stmt.join(Team, ProviderTeam.fk_team_id == Team.id).where(
            Team.fk_country == fk_country
        )
    return session.scalars(stmt).first()


def get_mapped_team_ids(session: Session, fk_elo_provider: int) -> set[int]:
    stmt = select(ProviderTeam.fk_team_id).where(
        ProviderTeam.fk_elo_provider == fk_elo_provider
    )
    return set(session.scalars(stmt).all())


def get_teams_in_competition(session: Session, league: str,
                             start_date: Date, end_date: Date) -> list[Team]:
    needle = league.strip().lower()
    comp_id = session.scalars(
        select(Competition.id).where(func.lower(Competition.name) == needle)
    ).first()
    if comp_id is None:
        comp_id = session.scalars(
            select(ProviderCompetition.fk_competition_id).where(
                func.lower(ProviderCompetition.external_id) == needle
            )
        ).first()
    if comp_id is None:
        return []

    home_ids = select(Match.fk_home_team).where(
        Match.fk_competition == comp_id, Match.date >= start_date, Match.date <= end_date,
    )
    away_ids = select(Match.fk_away_team).where(
        Match.fk_competition == comp_id, Match.date >= start_date, Match.date <= end_date,
    )
    stmt = (
        select(Team)
        .where(or_(Team.id.in_(home_ids), Team.id.in_(away_ids)))
        .order_by(Team.name)
    )
    return list(session.scalars(stmt).all())


def get_team_match_dates(session: Session, fk_team: int,
                         start_date: Date, end_date: Date) -> list[Date]:
    stmt = (
        select(Match.date)
        .where(
            or_(Match.fk_home_team == fk_team, Match.fk_away_team == fk_team),
            Match.date >= start_date,
            Match.date <= end_date,
        )
        .distinct()
        .order_by(Match.date)
    )
    return list(session.scalars(stmt).all())


def get_or_create_team(session: Session, name: str, fk_country: int) -> Team:
    team = get_or_create(
        session, Team,
        lookup={Team.name.key: name},
        defaults={Team.fk_country.key: fk_country},
    )
    if team.fk_country != fk_country:
        raise ValueError(f"Team {name!r} is already assigned to another country")
    return team


def create_team(session: Session, team: Team) -> Team:
    return get_or_create_team(session, team.name, team.fk_country)


def get_provider_team(session: Session, external_id: str,
                      fk_elo_provider: int) -> ProviderTeam | None:
    return session.get(ProviderTeam, (external_id, fk_elo_provider))


def get_provider_team_by_team_id(session: Session, fk_team_id: int,
                                 fk_elo_provider: int) -> ProviderTeam | None:
    stmt = select(ProviderTeam).where(
        ProviderTeam.fk_team_id == fk_team_id,
        ProviderTeam.fk_elo_provider == fk_elo_provider,
    )
    return session.scalars(stmt).first()


def get_provider_team_by_external_name(session: Session, external_name: str,
                                       fk_elo_provider: int) -> ProviderTeam | None:
    stmt = select(ProviderTeam).where(
        ProviderTeam.fk_elo_provider == fk_elo_provider,
        ProviderTeam.external_name == external_name,
    )
    return session.scalars(stmt).one_or_none()


def get_or_create_provider_team(session: Session, external_id: str, fk_elo_provider: int,
                                fk_team_id: int, external_name: str) -> ProviderTeam:
    provider_team = get_or_create(
        session, ProviderTeam,
        lookup={
            ProviderTeam.external_id.key: external_id,
            ProviderTeam.fk_elo_provider.key: fk_elo_provider,
        },
        defaults={
            ProviderTeam.fk_team_id.key: fk_team_id,
            ProviderTeam.external_name.key: external_name,
        },
    )
    if provider_team.fk_team_id != fk_team_id:
        raise ValueError(
            f"Provider team {external_id!r} is already mapped to another team"
        )
    if provider_team.external_name != external_name:
        provider_team.external_name = external_name
        session.flush()
    return provider_team


def create_provider_team(session: Session, provider_team: ProviderTeam) -> ProviderTeam:
    return get_or_create_provider_team(
        session,
        external_id=provider_team.external_id,
        fk_elo_provider=provider_team.fk_elo_provider,
        fk_team_id=provider_team.fk_team_id,
        external_name=provider_team.external_name,
    )


def get_or_create_competition(session: Session, name: str, type: str) -> Competition:
    competition = get_or_create(
        session,
        Competition,
        lookup={Competition.name.key: name},
        defaults={Competition.type.key: type},
    )
    if competition.type != type:
        raise ValueError(f"Competition {name!r} already exists with a different type")
    return competition


def get_or_create_provider_competition(session: Session, external_id: str, fk_elo_provider: int,
                                       fk_competition_id: int, external_name: str) -> ProviderCompetition:
    provider_comp = get_or_create(
        session,
        ProviderCompetition,
        lookup={
            ProviderCompetition.external_id.key: external_id,
            ProviderCompetition.fk_elo_provider.key: fk_elo_provider,
        },
        defaults={
            ProviderCompetition.fk_competition_id.key: fk_competition_id,
            ProviderCompetition.external_name.key: external_name,
        },
    )
    if provider_comp.fk_competition_id != fk_competition_id:
        raise ValueError(
            f"Provider competition {external_id!r} is already mapped to another competition"
        )
    if provider_comp.external_name != external_name:
        provider_comp.external_name = external_name
        session.flush()
    return provider_comp


def get_or_create_team_elo(session: Session, fk_team: int, fk_elo_provider: int, date: Date,
                           elo_value: float, hfa: float | None = None, rd: float | None = None,
                           overwrite: bool = False) -> TeamElo:
    team_elo = get_or_create(
        session,
        TeamElo,
        lookup={
            TeamElo.fk_team.key: fk_team,
            TeamElo.fk_elo_provider.key: fk_elo_provider,
            TeamElo.date.key: date,
        },
        defaults={
            TeamElo.elo_value.key: elo_value,
            TeamElo.hfa.key: hfa,
            TeamElo.rd.key: rd,
        },
    )
    if overwrite and team_elo.elo_value != elo_value:
        team_elo.elo_value = elo_value
        if hfa is not None:
            team_elo.hfa = hfa
        if rd is not None:
            team_elo.rd = rd
        session.flush()
    return team_elo


def get_or_create_match(session: Session, fk_home_team: int, fk_away_team: int, date: Date,
                        fk_competition: int | None = None, is_neutral_venue: bool | None = None,
                        home_goals: int | None = None, away_goals: int | None = None) -> Match:
    return get_or_create(
        session,
        Match,
        lookup={
            Match.fk_home_team.key: fk_home_team,
            Match.fk_away_team.key: fk_away_team,
            Match.date.key: date,
        },
        defaults={
            Match.fk_competition.key: fk_competition,
            Match.is_neutral_venue.key: is_neutral_venue,
            Match.home_goals.key: home_goals,
            Match.away_goals.key: away_goals,
        },
    )
