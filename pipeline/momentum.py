"""3b) MATCH MOMENTUM (expected threat, xT)
Reads data/futbol.db and writes:
  outputs/xt_grid.csv   xT value of each zone of a 12x8 grid
  outputs/momentum.csv  per match and minute: xT added by each team and a smoothed momentum line

StatsBomb data has no ready-made momentum line, so it is built from the events with the public "Expected Threat" method (Karun Singh, 2018):
  xT(zone) = P(shoot) * P(goal | shot) + P(move) * sum over target zones of P(move to target) * xT(target)
solved by iteration. Choices made here:
  - P(goal | shot) uses the mean StatsBomb xG of open-play and free-kick shots in the zone (less noisy than
    goals alone with ~900 shots). Penalties are excluded.
  - Moves = open-play passes (any outcome) and carries. Failed passes count as moves that reach no zone.
    Set-piece passes (corners, free kicks, throw-ins, goal kicks, kick-offs) are excluded.
  - Training sample = the 34 Leverkusen matches (both teams) plus the extra competitions downloaded by
    ingest.py (default: Euro 2024 and World Cup 2022, table xt_events). A grid trained on one dominant team
    would mostly describe that team's style; the wider sample has many teams and styles.
Momentum: xT added = xT(end) - xT(start) of each completed open-play pass and carry, positive values only,
summed per team and minute (the usual convention: losing the ball adds nothing). momentum = exponentially
weighted difference Leverkusen minus opponent, reset at half time. Above 0: Leverkusen on top. The decay
(0.75 per minute) is a display choice that smooths the line; it is not estimated from data.

Usage:  python momentum.py [--team "Bayer Leverkusen"]
"""
import argparse, csv, sqlite3
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DB = ROOT / 'data' / 'futbol.db'
OUT = ROOT / 'outputs'
NX, NY = 12, 8
SET_PIECES = ('Corner', 'Free Kick', 'Throw-in', 'Goal Kick', 'Kick Off')
DECAY = 0.75

def cell(x, y):
    cx = min(NX - 1, max(0, int(x / (120 / NX))))
    cy = min(NY - 1, max(0, int(y / (80 / NY))))
    return cx, cy

def write(name, rows):
    OUT.mkdir(exist_ok=True)
    with open(OUT / name, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    print(name, len(rows))

def build_grid(con):
    shots = defaultdict(int); xg = defaultdict(float); moves = defaultdict(int)
    trans = defaultdict(lambda: defaultdict(int))
    src = "(SELECT type, x, y, end_x, end_y, outcome, pass_type, shot_xg, shot_type FROM events UNION ALL " \
          "SELECT type, x, y, end_x, end_y, outcome, pass_type, shot_xg, shot_type FROM xt_events)"
    n = con.execute("SELECT COUNT(DISTINCT match_id) FROM xt_events").fetchone()[0] + con.execute("SELECT COUNT(*) FROM matches").fetchone()[0]
    print("xT training sample:", n, "matches")
    for x, y, t in con.execute(f"SELECT x, y, shot_xg FROM {src} WHERE type='Shot' AND x IS NOT NULL AND shot_type != 'Penalty'"):
        c = cell(x, y); shots[c] += 1; xg[c] += t or 0
    q = f"""SELECT type, x, y, end_x, end_y, outcome FROM {src}
           WHERE type IN ('Pass', 'Carry') AND x IS NOT NULL AND end_x IS NOT NULL
             AND (pass_type IS NULL OR pass_type NOT IN (%s))""" % ','.join('?' * len(SET_PIECES))
    for typ, x, y, ex, ey, outcome in con.execute(q, SET_PIECES):
        c = cell(x, y); moves[c] += 1
        if typ == 'Carry' or outcome == 'Complete':
            trans[c][cell(ex, ey)] += 1
    cells = [(i, j) for i in range(NX) for j in range(NY)]
    s, g, m, T = {}, {}, {}, {}
    for c in cells:
        tot = shots[c] + moves[c]
        s[c] = shots[c] / tot if tot else 0
        m[c] = moves[c] / tot if tot else 0
        g[c] = xg[c] / shots[c] if shots[c] else 0
        T[c] = {d: n / moves[c] for d, n in trans[c].items()} if moves[c] else {}
    xt = {c: 0.0 for c in cells}
    for it in range(1000):
        new = {c: s[c] * g[c] + m[c] * sum(p * xt[d] for d, p in T[c].items()) for c in cells}
        diff = max(abs(new[c] - xt[c]) for c in cells); xt = new
        if diff < 1e-6:
            break
    print("xT iterations:", it + 1, "last change:", "%.1e" % diff)
    return xt, shots, moves

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--team', default='Bayer Leverkusen'); a = ap.parse_args()
    con = sqlite3.connect(DB)
    xt, shots, moves = build_grid(con)
    write('xt_grid.csv', [dict(cx=c[0], cy=c[1], x0=c[0] * 120 / NX, y0=c[1] * 80 / NY, xt=round(v, 4),
                               shots=shots[c], moves=moves[c]) for c, v in sorted(xt.items())])

    rows = []
    for (mid,) in con.execute('SELECT DISTINCT match_id FROM events ORDER BY match_id'):
        per = defaultdict(lambda: [0.0, 0.0, 0, 0])  # (period, minute) -> xt_for, xt_against, goals_for, goals_against
        last = {}
        for period, minute in con.execute('SELECT period, MAX(minute) FROM events WHERE match_id=? AND period<=2 GROUP BY period', (mid,)):
            last[period] = minute
        q = """SELECT period, minute, team, type, x, y, end_x, end_y, outcome FROM events
               WHERE match_id=? AND period<=2 AND type IN ('Pass','Carry') AND x IS NOT NULL AND end_x IS NOT NULL
                 AND (pass_type IS NULL OR pass_type NOT IN (%s))""" % ','.join('?' * len(SET_PIECES))
        for period, minute, team, typ, x, y, ex, ey, outcome in con.execute(q, (mid,) + SET_PIECES):
            if typ == 'Pass' and outcome != 'Complete':
                continue
            add = xt[cell(ex, ey)] - xt[cell(x, y)]
            if add > 0:
                per[(period, minute)][0 if team == a.team else 1] += add
        for period, minute, team, typ, outcome in con.execute(
                "SELECT period, minute, team, type, outcome FROM events WHERE match_id=? AND period<=2 AND "
                "((type='Shot' AND outcome='Goal') OR type='Own Goal For')", (mid,)):
            per[(period, minute)][2 if team == a.team else 3] += 1
        t = 0
        for period in (1, 2):
            if period not in last:
                continue
            mom = 0.0
            for minute in range(45 * (period - 1), last[period] + 1):
                f, ag, gf, ga = per.get((period, minute), [0, 0, 0, 0])
                mom = DECAY * mom + (f - ag)
                rows.append(dict(match_id=mid, t=t, period=period, minute=minute, xt_for=round(f, 4), xt_against=round(ag, 4),
                                 momentum=round(mom, 4), goal_for=gf, goal_against=ga))
                t += 1
    write('momentum.csv', rows)

if __name__ == '__main__':
    main()
