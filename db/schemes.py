from sqlalchemy.orm import DeclarativeBase, relationship

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from datetime import date as Date

class Base(DeclarativeBase):
    pass


class EloProvider(Base):
    __tablename__ = "elo_provider"

    id: Mapped[int] = mapped_column(
        primary_key = True
    )
    name: Mapped[str] = mapped_column(
        String(255),
        nullable = False,
        unique = True
    )
    
class Country(Base):
    __tablename__ = "country"

    id: Mapped[int] = mapped_column(
        primary_key=True
    )

    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        unique=True
    )


class Team(Base):
    __tablename__ = "team"

    id: Mapped[int] = mapped_column(
        primary_key = True
    )
    name: Mapped[str] = mapped_column(
        String(255),
        nullable = False,
        unique = True
    )
    fk_country: Mapped[int] = mapped_column(
        ForeignKey("country.id"),
        nullable = False
    )

class ProviderCountry(Base):
    __tablename__ = "provider_country"

    external_id: Mapped[str] = mapped_column(
        String(255),
        nullable = False,
        primary_key = True
    )
    fk_elo_provider: Mapped[int] = mapped_column(
        ForeignKey("elo_provider.id"),
        nullable = False,
        primary_key = True,

    )
    fk_country_id: Mapped[int] = mapped_column(
        ForeignKey("country.id"),
        nullable = False
    )
    external_name: Mapped[str] = mapped_column(
        String(255),
        nullable = False
    )

    country: Mapped["Country"] = relationship()
    elo_provider: Mapped["EloProvider"] = relationship()

    __table_args__ = (
        Index("idx_provider_country_external_name", "fk_elo_provider", "external_name"),
    )

class ProviderTeam(Base):
    __tablename__ = "provider_team"

    external_id: Mapped[str] = mapped_column(
        String(255),
        nullable = False,
        primary_key = True
    )
    fk_elo_provider: Mapped[int] = mapped_column(
        ForeignKey("elo_provider.id"),
        nullable = False,
        primary_key = True,

    )
    fk_team_id: Mapped[int] = mapped_column(
        ForeignKey("team.id"),
        nullable = False
    )
    external_name: Mapped[str] = mapped_column(
        String(255),
        nullable = False
    )

    team: Mapped["Team"] = relationship()
    elo_provider: Mapped["EloProvider"] = relationship()

    __table_args__ = (
        Index("idx_provider_team_external_name", "fk_elo_provider", "external_name"),
    )


class TeamElo(Base):
    __tablename__ = "team_elo"

    id: Mapped[int] = mapped_column(
        primary_key = True
    )
    fk_team: Mapped[int] = mapped_column(
        ForeignKey("team.id"),
        nullable = False
    )
    fk_elo_provider: Mapped[int] = mapped_column(
        ForeignKey("elo_provider.id"),
        nullable = False
    )
    date: Mapped[Date] = mapped_column(
        nullable = False
    )
    elo_value: Mapped[float] = mapped_column(
        nullable = False
    )
    hfa: Mapped[float | None] = mapped_column()
    rd: Mapped[float | None] = mapped_column()

    __table_args__ = (
        UniqueConstraint("fk_team", "fk_elo_provider", "date"),
    )

class Competition(Base):
    __tablename__ = "competition"

    id: Mapped[int] = mapped_column(
        primary_key = True
    )
    name: Mapped[str] = mapped_column(
        String(255),
        nullable = False,
        unique = True
    )
    type: Mapped[str] = mapped_column(
        String(255),
        nullable = False
    )


class ProviderCompetition(Base):
    __tablename__ = "provider_competition"

    external_id: Mapped[str] = mapped_column(
        String(255),
        nullable = False,
        primary_key = True
    )
    fk_elo_provider: Mapped[int] = mapped_column(
        ForeignKey("elo_provider.id"),
        nullable = False,
        primary_key = True
    )
    fk_competition_id: Mapped[int] = mapped_column(
        ForeignKey("competition.id"),
        nullable = False
    )
    external_name: Mapped[str] = mapped_column(
        String(255),
        nullable = False
    )

    competition: Mapped["Competition"] = relationship()
    elo_provider: Mapped["EloProvider"] = relationship()

    __table_args__ = (
        Index("idx_provider_competition_external_name", "fk_elo_provider", "external_name"),
    )


class Match(Base):
    __tablename__ = "match"

    id: Mapped[int] = mapped_column(
        primary_key = True
    )
    fk_home_team: Mapped[int] = mapped_column(
        ForeignKey("team.id"),
        nullable = False
    )
    fk_away_team: Mapped[int] = mapped_column(
        ForeignKey("team.id"),
        nullable = False
    )
    fk_competition: Mapped[int | None] = mapped_column(
        ForeignKey("competition.id"),
        nullable = True
    )
    date: Mapped[Date] = mapped_column(
        nullable = False
    )
    is_neutral_venue: Mapped[bool | None] = mapped_column()
    home_goals: Mapped[int | None] = mapped_column()
    away_goals: Mapped[int | None] = mapped_column()

    __table_args__ = (
        UniqueConstraint("fk_home_team", "fk_away_team", "date"),
        CheckConstraint("fk_home_team <> fk_away_team"),
        CheckConstraint("home_goals >= 0"),
        CheckConstraint("away_goals >= 0"),
        CheckConstraint(
            """
            (home_goals IS NULL AND away_goals IS NULL)
            OR
            (home_goals IS NOT NULL AND away_goals IS NOT NULL)
            """
        ),

    )