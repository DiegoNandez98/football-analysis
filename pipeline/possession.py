"""3c) BALLS WON AND LOST
Reads data/futbol.db and writes outputs/turnovers.csv: every action where the team wins or loses the ball,
with its location (team attacking left to right, StatsBomb 120x80).

  Won  = successful ball recoveries, interceptions won, tackles won
  Lost = dispossessed, miscontrols, failed dribbles, passes that do not reach a team-mate
         (incomplete, out of play or offside)

Usage:  python possession.py [--team "Bayer Leverkusen"]
"""
import argparse, csv, sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DB = ROOT / 'data' / 'futbol.db'
OUT = ROOT / 'outputs'
WIN_OK = ('Won', 'Success In Play', 'Success Out')

def classify(typ, outcome, duel_type):
    if typ == 'Ball Recovery' and outcome == 'Success':
        return 'Won', 'Recovery'
    if typ == 'Interception' and outcome in WIN_OK:
        return 'Won', 'Interception'
    if typ == 'Duel' and duel_type == 'Tackle' and outcome in WIN_OK:
        return 'Won', 'Tackle'
    if typ == 'Dispossessed':
        return 'Lost', 'Dispossessed'
    if typ == 'Miscontrol':
        return 'Lost', 'Miscontrol'
    if typ == 'Dribble' and outcome == 'Incomplete':
        return 'Lost', 'Failed dribble'
    if typ == 'Pass' and outcome in ('Incomplete', 'Out', 'Pass Offside'):
        return 'Lost', 'Failed pass'
    return None

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--team', default='Bayer Leverkusen'); a = ap.parse_args()
    con = sqlite3.connect(DB)
    rows = []
    q = """SELECT match_id, period, minute, player, type, outcome, duel_type, x, y FROM events
           WHERE team=? AND x IS NOT NULL ORDER BY match_id, idx"""
    for mid, period, minute, player, typ, outcome, duel_type, x, y in con.execute(q, (a.team,)):
        c = classify(typ, outcome, duel_type)
        if c:
            rows.append(dict(match_id=mid, period=period, minute=minute, player=player, kind=c[0], action=c[1], x=x, y=y))
    OUT.mkdir(exist_ok=True)
    with open(OUT / 'turnovers.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    won = sum(r['kind'] == 'Won' for r in rows)
    print('turnovers.csv', len(rows), 'rows:', won, 'won,', len(rows) - won, 'lost')

if __name__ == '__main__':
    main()
