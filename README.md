# Football Analysis

A football analyst's workbench built with Python and Streamlit: Bayer Leverkusen's unbeaten 2023/24 Bundesliga season,
analysed from StatsBomb event data and 360 freeze frames.

- **Season:** three key findings (late goals, game state, chance creation while winning), chances by game state,
  xG created and conceded by matchday, pressing (PPDA) and territorial control (field tilt).
- **Match by match:** overview, xG flow, xG by 15-minute block, shot map, initiative, match momentum (expected threat, xT),
  where the ball is won and lost, pass network, pass zones, defensive block and a player's action area.
- **Pressing:** how fast Leverkusen win the ball back after losing it (counter-press), by zone and match, where they press,
  what their high ball wins lead to, and who leads the press. Season or single match, always against the opponents.
- **Players:** non-penalty xG and xA per 90, squad numbers.
- **Breaking lines (360):** opponents bypassed by each pass, an open approximation of "packing" built from the 360 freeze
  frames, with its limits stated: player ranking, the passes on the pitch, Leverkusen vs opponents.

## Data

[StatsBomb Open Data](https://github.com/statsbomb/open-data): 1. Bundesliga 2023/24 (competition 9, season 281), all 34
Bayer Leverkusen matches, with 360 freeze frames. The xT model is also trained on Euro 2024 and the 2022 World Cup.

## How it is built

```
pipeline/ingest.py      download events, line-ups, 360 frames, and the extra matches used to train xT
pipeline/build_db.py    load everything into a SQLite database
pipeline/compute.py     team, match, shot, game-state, pass-network, action and player metrics
pipeline/momentum.py    expected threat (xT) model (12x8 grid, Karun Singh's method) and per-minute momentum
pipeline/possession.py  balls won and lost, with locations
pipeline/pressing.py    ball losses, time to win the ball back, pressures and ball wins
pipeline/lines.py       opponents bypassed per pass from the 360 freeze frames
data/                   the CSV outputs the app reads
app.py, charts.py       Streamlit app and Plotly charts
```

The pipeline uses the Python standard library only. To rebuild the data:

```bash
cd pipeline
python ingest.py
python build_db.py
python compute.py && python momentum.py && python possession.py && python pressing.py && python lines.py
cp outputs/*.csv ../data/ && rm ../data/lines_passes.csv
```

Quality check: the computed totals (90 points, 89 goals scored, 24 conceded) match the real season.

## Run locally

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Definitions

- **xG:** probability that a shot becomes a goal (StatsBomb model). **npxG:** xG without penalties. **xA:** xG of the shots created by a player's passes.
- **Game state:** the score from Leverkusen's side just before each moment: winning, drawing or losing.
- **PPDA:** opponent passes in their own 60% of the pitch, divided by our defensive actions (tackles, interceptions, fouls) in that area. The season value is the ratio of the season totals.
- **Field tilt:** our share of final-third passes.
- **Progressive pass or carry:** moves the ball forward and at least 25% closer to the centre of the opponent goal (corners excluded).
- **xT and momentum:** the value of having the ball in each zone. The xT gained by completed open-play passes and carries is summed per minute (Leverkusen minus opponent), smoothed with a 0.75 decay per minute and reset at half time.
- **Counter-press:** an in-play loss (incomplete open-play pass, failed dribble, dispossessed, miscontrol) is won back when the team's next on-ball action (pass, carry, shot, completed dribble, successful recovery, interception or tackle won) happens; time from StatsBomb timestamps. Counter-pressures use StatsBomb's own flag.
- **Opponents bypassed:** opponents (goalkeeper excluded) between the ball and the goal when a completed open-play pass is played and behind the ball where it is received. Counted only when the camera saw at least 80% of the pitch strip the pass crosses.

PPDA, field tilt, progressive actions, xT and opponents bypassed follow common public definitions, not any provider's proprietary ones.
