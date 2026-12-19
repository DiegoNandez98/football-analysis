"""3d) BREAKING LINES (360 freeze frames)
Reads data/futbol.db and the StatsBomb 360 files (data/raw/statsbomb/three-sixty/) and writes:
  outputs/lines_passes.csv   every completed open-play pass that has a 360 frame: opponents bypassed, view coverage
  outputs/lines_players.csv  per player, season: opponents bypassed per 90 and per pass, overall and under pressure
  outputs/lines_teams.csv    per match: opponents bypassed by Leverkusen and by the opponent
  outputs/lines_frames.csv   player positions of the top passes of each player, to draw them

Opponents bypassed (an open approximation of "packing"):
  For a completed open-play pass, count the opponents (goalkeeper excluded) who stand between the ball and
  the opponent goal when the pass is played, and behind the ball where it is received. With StatsBomb
  coordinates (team attacking left to right) that is an opponent with  start_x < opponent_x < end_x.
Limits, shown in the app:
  - 360 frames show only the players inside the broadcast camera view (visible_area). Players out of view are
    missing, so a pass counts only if the camera saw at least MIN_COVER of the pitch strip it crosses.
  - The frame is the moment the pass is played. Opponents move while the ball travels.
  - A long diagonal can "bypass" an opponent far from the ball. Packing models have the same limit.
  - Not every event has a frame; per-90 values use only passes with a reliable view.

Usage:  python lines.py [--team "Bayer Leverkusen"]
"""
import argparse, csv, json, sqlite3
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DB = ROOT / 'data' / 'futbol.db'
FRAMES = ROOT / 'data' / 'raw' / 'statsbomb' / 'three-sixty'
OUT = ROOT / 'outputs'
SET_PIECES = ('Corner', 'Free Kick', 'Throw-in', 'Goal Kick', 'Kick Off')
MIN_COVER = 0.8
TOP_PASSES = 5


def write(name, rows):
    OUT.mkdir(exist_ok=True)
    with open(OUT / name, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    print(f'{name}: {len(rows)} rows')


def inside(px, py, poly):
    """Ray casting: is (px, py) inside the polygon [x0, y0, x1, y1, ...]?"""
    pts = list(zip(poly[0::2], poly[1::2]))
    hit = False
    for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
        if (y1 > py) != (y2 > py) and px < x1 + (py - y1) * (x2 - x1) / (y2 - y1):
            hit = not hit
    return hit


def coverage(x0, x1, poly):
    """Share of the pitch strip between x0 and x1 (full width) inside the camera view, on a 2-yard grid."""
    xs = [x0 + (x1 - x0) * (i + 0.5) / 8 for i in range(8)]
    ys = [1 + 2 * j for j in range(40)]
    return sum(inside(x, y, poly) for x in xs for y in ys) / (len(xs) * len(ys))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--team', default='Bayer Leverkusen'); a = ap.parse_args()
    con = sqlite3.connect(DB); con.row_factory = sqlite3.Row
    names = {r['player']: r['nickname'] or r['player'] for r in con.execute('SELECT DISTINCT player, nickname FROM lineups')}
    nm = lambda p: names.get(p, p)
    passes, frames_of = [], {}
    for (mid,) in con.execute('SELECT match_id FROM matches ORDER BY match_date').fetchall():
        f = FRAMES / f'{mid}.json'
        if not f.exists():
            continue
        fr = {x['event_uuid']: x for x in json.loads(f.read_text())}
        q = """SELECT id, team, player, period, minute, second, x, y, end_x, end_y, under_pressure FROM events
               WHERE match_id=? AND type='Pass' AND outcome='Complete' AND period<=4
                 AND (pass_type IS NULL OR pass_type NOT IN (%s))""" % ','.join('?' * len(SET_PIECES))
        for e in con.execute(q, (mid,) + SET_PIECES):
            x = fr.get(e['id'])
            if not x or e['end_x'] is None:
                continue
            x0, x1 = e['x'], e['end_x']
            opp = [p['location'] for p in x['freeze_frame'] if not p['teammate'] and not p['keeper']]
            by = sum(1 for ox, oy in opp if x0 < ox < x1) if x1 > x0 else 0
            cov = coverage(min(x0, x1), max(x0, x1), x['visible_area']) if x1 != x0 else 1.0
            passes.append(dict(match_id=mid, event_id=e['id'], side='For' if e['team'] == a.team else 'Against', team=e['team'],
                               player=nm(e['player']), period=e['period'], minute=e['minute'], x=round(x0, 1), y=round(e['y'], 1),
                               ex=round(x1, 1), ey=round(e['end_y'], 1), bypassed=by, coverage=round(cov, 2),
                               reliable=int(cov >= MIN_COVER), under_pressure=e['under_pressure']))
            frames_of[e['id']] = x
    write('lines_passes.csv', passes)

    ok = [p for p in passes if p['reliable']]
    print(f'Completed open-play passes with a frame: {len(passes)}; reliable view (>= {MIN_COVER:.0%} of the strip): {len(ok)}')

    # per player (our team): minutes from the lineups
    mins = {nm(r['player']): r['m'] for r in con.execute('SELECT player, SUM(minutes) m FROM lineups WHERE team=? GROUP BY player', (a.team,))}
    allp = Counter(p['player'] for p in passes if p['side'] == 'For')
    agg = defaultdict(Counter)
    for p in ok:
        if p['side'] != 'For':
            continue
        c = agg[p['player']]
        c['passes'] += 1; c['bypassed'] += p['bypassed']; c['line_breaking'] += p['bypassed'] >= 1
        if p['under_pressure']:
            c['up_passes'] += 1; c['up_bypassed'] += p['bypassed']
    players = []
    for pl, c in agg.items():
        m = mins.get(pl) or 0
        if m < 1:
            continue
        share = c['passes'] / max(1, allp[pl])  # share of this player's framed passes with a reliable view
        # per 90 over the minutes "seen": minutes scaled by the share of passes with a reliable view
        seen = m * share
        players.append(dict(player=pl, minutes=round(m), passes_reliable=c['passes'], passes_framed=allp[pl],
                            bypassed=c['bypassed'], bypassed_p90=round(90 * c['bypassed'] / seen, 2) if seen else None,
                            bypassed_per_pass=round(c['bypassed'] / c['passes'], 3),
                            line_breaking_pct=round(100 * c['line_breaking'] / c['passes'], 1),
                            up_passes=c['up_passes'],
                            up_bypassed_per_pass=round(c['up_bypassed'] / c['up_passes'], 3) if c['up_passes'] else None))
    players.sort(key=lambda r: -r['minutes'])
    write('lines_players.csv', players)

    # per match and team
    teams = []
    for mid in sorted({p['match_id'] for p in passes}):
        row = dict(match_id=mid)
        for side in ('For', 'Against'):
            sp = [p for p in ok if p['match_id'] == mid and p['side'] == side]
            k = 'for' if side == 'For' else 'against'
            row[f'passes_{k}'] = len(sp)
            row[f'bypassed_{k}'] = sum(p['bypassed'] for p in sp)
            row[f'per_pass_{k}'] = round(row[f'bypassed_{k}'] / len(sp), 3) if sp else None
        teams.append(row)
    write('lines_teams.csv', teams)

    # positions for the top passes of each of our players (to draw them)
    rows = []
    for pl in agg:
        top = sorted((p for p in ok if p['side'] == 'For' and p['player'] == pl), key=lambda p: (-p['bypassed'], p['match_id']))[:TOP_PASSES]
        for rank, p in enumerate(top, 1):
            x = frames_of[p['event_id']]
            va = x['visible_area']
            base = dict(event_id=p['event_id'], player=pl, rank=rank, match_id=p['match_id'], period=p['period'], minute=p['minute'],
                        px=p['x'], py=p['y'], pex=p['ex'], pey=p['ey'], n_bypassed=p['bypassed'], under_pressure=p['under_pressure'])
            rows.append(dict(base, role='visible_area', x='', y='', bypassed='', poly=' '.join(f'{v:.1f}' for v in va)))
            for f in x['freeze_frame']:
                ox, oy = f['location']
                role = 'actor' if f['actor'] else ('teammate' if f['teammate'] else ('keeper' if f['keeper'] else 'opponent'))
                rows.append(dict(base, role=role, x=round(ox, 1), y=round(oy, 1),
                                 bypassed=int(role == 'opponent' and p['x'] < ox < p['ex']), poly=''))
    write('lines_frames.csv', rows)


if __name__ == '__main__':
    main()
