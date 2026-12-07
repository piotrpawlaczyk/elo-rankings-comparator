from datetime import timedelta
import pandas as pd


def check_clubelo_from_to_coverage(path: str = "data/clubelo-club-rankings.csv") -> None:
    df = pd.read_csv(path, low_memory=False)
    df = df.dropna(subset=["Club", "From", "To", "Elo"]).copy()
    df["From"] = pd.to_datetime(df["From"]).dt.date
    df["To"] = pd.to_datetime(df["To"]).dt.date

    # Deduplicate identical (Club, From, To) keeping latest updated_at
    df = df.sort_values("updated_at").drop_duplicates(
        subset=["Club", "Country", "From", "To"], keep="last"
    )

    clubs_with_gaps = 0
    total_gaps = 0
    sample_gaps: list[tuple] = []
    eng_gaps: list[tuple] = []

    for (club, country), group in df.groupby(["Club", "Country"]):
        group = group.sort_values(["From", "To"])
        max_to = None
        club_has_gap = False

        for row in group.itertuples(index=False):
            if max_to is not None and row.From > max_to + timedelta(days=1):
                gap_start = max_to + timedelta(days=1)
                gap_end = row.From - timedelta(days=1)
                gap_days = (gap_end - gap_start).days + 1
                total_gaps += 1
                club_has_gap = True
                entry = (club, country, str(gap_start), str(gap_end), gap_days)
                if len(sample_gaps) < 10:
                    sample_gaps.append(entry)
                if country == "ENG" and len(eng_gaps) < 10:
                    eng_gaps.append(entry)

            if max_to is None or row.To > max_to:
                max_to = row.To

        if club_has_gap:
            clubs_with_gaps += 1

    print("=== CLUBELO: pokrycie przedzialow [From, To] ===")
    print(f"Klubow ogolem: {df.groupby(['Club', 'Country']).ngroups}")
    print(f"Klubow z lukami (niepokryte dni): {clubs_with_gaps}")
    print(f"Laczna liczba luk: {total_gaps}")
    print("Przykladowe luki (club, country, od, do, dni):")
    for g in sample_gaps:
        print(" ", g)
    if eng_gaps:
        print("Przykladowe luki w ENG:")
        for g in eng_gaps:
            print(" ", g)


def check_opta_daily_coverage(path: str = "data/opta-club-rankings.csv") -> None:
    df = pd.read_csv(path, low_memory=False)
    df = df.dropna(subset=["id", "team", "date", "rating"]).copy()
    df["date"] = pd.to_datetime(df["date"]).dt.date
    df = df.sort_values("updated_at").drop_duplicates(subset=["id", "date"], keep="last")

    # Check top clubs (e.g. Arsenal ENG) + global summary
    arsenal = df[df["id"] == "4dsgumo7d4zupm2ugsvm4zm4d"].sort_values("date")
    ars_dates = arsenal["date"].tolist()
    ars_gaps = [
        (str(ars_dates[i] + timedelta(days=1)), str(ars_dates[i + 1] - timedelta(days=1)), (ars_dates[i + 1] - ars_dates[i]).days - 1)
        for i in range(len(ars_dates) - 1)
        if ars_dates[i + 1] > ars_dates[i] + timedelta(days=1)
    ]

    print("\n=== OPTA: brak kolumn From/To — sprawdzam ciaglosc kolumny date ===")
    print(f"Unikalnych klubow (id): {df['id'].nunique()}")
    print(f"Arsenal (ENG) — zakres: {ars_dates[0]} -> {ars_dates[-1]}, dni z wpisem: {len(ars_dates)}")
    print(f"Arsenal (ENG) — liczba luk (brakujacych dni): {len(ars_gaps)}, lacznie brakujacych dni: {sum(g[2] for g in ars_gaps)}")
    print("Najwieksze luki dla Arsenalu (od, do, brakujacych_dni):")
    for g in sorted(ars_gaps, key=lambda x: -x[2])[:8]:
        print(" ", g)


if __name__ == "__main__":
    check_clubelo_from_to_coverage()
    check_opta_daily_coverage()
