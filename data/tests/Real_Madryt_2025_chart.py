
import pandas as pd
import matplotlib.pyplot as plt

df = pd.read_csv("data/clubelo-club-rankings.csv")

# Parse dates
df["From"] = pd.to_datetime(df["From"])
df["To"] = pd.to_datetime(df["To"])

start_year = 2024
year = 2025
real = df[
    (df["Club"] == "Lech") &
    (df["From"].dt.year <= year) &
    (df["To"].dt.year >= start_year)
].copy()


df = df.sort_values("updated_at")

df = df.drop_duplicates(
    subset=["Club", "date"],
    keep="last"
)
plt.figure(figsize=(14, 6))

plt.step(
    real["From"],
    real["Elo"],
    where="post",
    linewidth=1.8
)

plt.title(f"Real Madrid – ClubElo Rating ({year})")
plt.xlabel("Date")
plt.ylabel("Elo Rating")
plt.xlim(pd.Timestamp(f"{start_year}-01-01"), pd.Timestamp(f"{year+1}-01-01"))
plt.grid(True, alpha=0.3)

plt.tight_layout()
plt.savefig(f"real_madrid_{year}.png", dpi=150, bbox_inches="tight")
