# Beyond the Scoreline

A football analyst's workbench built with Python and Streamlit.

- **Team analysis: Bayer Leverkusen 2023/24.** The unbeaten Bundesliga season, analysed from event data.
  - **Season:** xG created and conceded by matchday, pressing (PPDA) and territorial control (field tilt).
  - **Match by match:** overview, xG flow, xG every 15 minutes, match momentum (expected threat, xT), initiative every 15 minutes, where the ball is won and lost, shot map, pass network, pass zones, defensive block and a player's action area.
  - **Players:** xG and xA per 90, plus squad numbers.
- **Player scouting: Premier League 2020/21.**
  - Defender percentile profile (pizza chart) and striker comparison (radar).
  - Ball progression across the league (beeswarm).
  - Goalkeeper passing styles.

## Data

- [StatsBomb Open Data](https://github.com/statsbomb/open-data): 1. Bundesliga 2023/24, all 34 Bayer Leverkusen matches (competition 9, season 281).
- FBref CSV exports, Premier League 2020/21: shooting, defending and progression.
- A separate multi-club goalkeeper sample (`Excel-Porteros.csv`) whose league and season are not stated.

## How it is built

```
pipeline/ingest.py      download StatsBomb events, lineups and matches (+ copy local CSVs with --csv-dir)
pipeline/build_db.py    load everything into a SQLite database
pipeline/compute.py     team, match, shot, pass-network, action and player metrics
pipeline/momentum.py    expected threat (xT) model (12x8 grid, Karun Singh's method) and per-minute momentum
pipeline/possession.py  balls won and lost, with locations
data/                   the CSV outputs the app reads
app.py, charts.py       Streamlit app and Plotly charts
```

The pipeline uses the Python standard library only. To rebuild the data:

```bash
cd pipeline
python ingest.py --csv-dir /path/to/csvs
python build_db.py
python compute.py && python momentum.py && python possession.py
cp outputs/*.csv ../data/
```

Quality check: the computed totals (90 points, 89 goals scored, 24 conceded) match the real season.

## Run locally

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Definitions

- **xG:** probability that a shot becomes a goal (StatsBomb model). **xA:** xG of the shots created by a player's passes.
- **PPDA:** opponent passes in their own 60% of the pitch, divided by our defensive actions (tackles, interceptions, fouls) in that area.
- **Field tilt:** our share of final-third passes.
- **Progressive pass:** a completed pass that moves the ball at least 25% closer to goal (corners excluded).
- **xT and momentum:** the value of having the ball in each zone. The xT gained by completed open-play passes and carries is summed per minute (Leverkusen minus opponent), smoothed with a 0.75 decay per minute and reset at half time.

PPDA, field tilt, progressive passes and xT follow common public definitions, not any provider's proprietary ones.
