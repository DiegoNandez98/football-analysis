"""3) COMPUTATION
Reads data/futbol.db and computes the tables the dashboard draws (outputs/*.csv).
Tables:
  matches.csv      results + team metrics per match (xG, non-penalty xG, shots, PPDA with its parts, field tilt,
                   progressive passes)
  shots.csv        shots with xG, coordinates, period and game state (score before the shot)
  gamestate.csv    per match: minutes, xG and shots while winning, drawing and losing
  late_goals.csv   per match: goals from the 85th minute on, and the points they changed
  net_nodes.csv    average position and pass volume per player until the first substitution
  net_edges.csv    passer-receiver pairs with >= 3 completed passes
  actions.csv      the team's passes and defensive actions
  players.csv      team players, season: minutes, goals, non-penalty xG, xA, progressive and defensive actions per 90

Definitions:
  PPDA         = opponent passes in their own 60% of the pitch / our defensive actions (tackles, interceptions, fouls) there.
                 Lower = more intense pressing. Both parts are saved, so a season value is the ratio of the sums.
  Field tilt   = share of final-third passes played by us (territorial dominance).
  Progressive  = completed pass or carry that moves the ball forward and at least 25% closer to the centre of the
                 opponent goal (corners excluded). Same rule for passes and carries.
  Game state   = score from our side just before the event: winning, drawing or losing.
  Coordinates are StatsBomb's 120 x 80 yards.
  xA           = sum of the xG of shots created by the player's pass.

Usage:  python compute.py [--team "Bayer Leverkusen"]
"""
import argparse, csv, math, sqlite3
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DB = ROOT / 'data' / 'futbol.db'
OUT = ROOT / 'outputs'
DEF_TYPES = ('Interception', 'Ball Recovery', 'Block', 'Clearance', 'Foul Committed')
DEF_LABEL = {'Interception': 'Interception', 'Ball Recovery': 'Recovery', 'Block': 'Block', 'Clearance': 'Clearance',
             'Foul Committed': 'Foul', 'Duel': 'Tackle', 'Pressure': 'Pressure'}

def write(name, rows):
    OUT.mkdir(exist_ok=True)
    with open(OUT / name, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    print(f'{name}: {len(rows)} rows')

def r(v, n=2):
    return None if v is None else round(v, n)

def STATE(d):
    return 'Winning' if d > 0 else ('Drawing' if d == 0 else 'Losing')

def is_prog(x, y, ex, ey, pass_type):
    d0 = math.hypot(120 - x, 40 - y); d1 = math.hypot(120 - ex, 40 - ey)
    return int(d1 <= 0.75 * d0 and ex > x and pass_type != 'Corner')

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--team', default='Bayer Leverkusen')
    TEAM = ap.parse_args().team
    con = sqlite3.connect(DB); con.row_factory = sqlite3.Row
    q = lambda sql, *a: con.execute(sql, a).fetchall()
    names = {}
    for row in q('SELECT DISTINCT player, nickname FROM lineups'):
        names[row['player']] = row['nickname'] or row['player']
    nm = lambda p: names.get(p, p)
    short = lambda p: nm(p).split()[-1] if p else p

    matches, shots, nodes, edges, actions, gstate, late = [], [], [], [], [], [], []
    for m in q('SELECT * FROM matches WHERE ? IN (home_team, away_team) ORDER BY match_date', TEAM):
        mid = m['match_id']; home = m['home_team'] == TEAM
        opp = m['away_team'] if home else m['home_team']
        gf, ga = (m['home_score'], m['away_score']) if home else (m['away_score'], m['home_score'])
        ev = q('SELECT * FROM events WHERE match_id=? AND period<=4 ORDER BY idx', mid)
        goals = sorted((e['period'], e['minute'] * 60 + e['second'], 1 if e['team'] == TEAM else -1) for e in ev
                       if (e['type'] == 'Shot' and e['outcome'] == 'Goal') or e['type'] == 'Own Goal For')
        diff = lambda period, secs: sum(g[2] for g in goals if (g[0], g[1]) < (period, secs))  # our goal difference before
        side = {}
        for t in (TEAM, opp):
            o = opp if t == TEAM else TEAM
            te = [e for e in ev if e['team'] == t]; oe = [e for e in ev if e['team'] == o]
            sh = [e for e in te if e['type'] == 'Shot']
            ps = [e for e in te if e['type'] == 'Pass']
            ops = [e for e in oe if e['type'] == 'Pass']
            build = sum(1 for e in ops if e['x'] is not None and e['x'] <= 72)
            dfa = sum(1 for e in te if e['x'] is not None and e['x'] >= 48 and
                      (e['type'] in ('Interception', 'Foul Committed') or (e['type'] == 'Duel' and e['duel_type'] == 'Tackle')))
            ft, oft = sum(1 for e in ps if e['x'] >= 80), sum(1 for e in ops if e['x'] >= 80)
            side[t] = dict(xg=r(sum(e['shot_xg'] or 0 for e in sh)), shots=len(sh), ppda_passes=build, ppda_def=dfa,
                           npxg=r(sum(e['shot_xg'] or 0 for e in sh if e['shot_type'] != 'Penalty')),
                           sot=sum(1 for e in sh if e['outcome'] in ('Goal', 'Saved', 'Saved To Post')),
                           passes=len(ps), pass_pct=r(100 * sum(1 for e in ps if e['outcome'] == 'Complete') / max(1, len(ps)), 1),
                           ppda=r(build / max(1, dfa), 1), field_tilt=r(100 * ft / max(1, ft + oft), 1),
                           prog=sum(1 for e in ps if e['outcome'] == 'Complete' and is_prog(e['x'], e['y'], e['end_x'], e['end_y'], e['pass_type'])))
            for e in sh:
                shots.append(dict(match_id=mid, side='For' if t == TEAM else 'Against', team=t, player=nm(e['player']),
                                  period=e['period'], minute=e['minute'], second=e['second'], x=e['x'], y=e['y'],
                                  xg=r(e['shot_xg'], 3), outcome=e['outcome'], is_goal=int(e['outcome'] == 'Goal'),
                                  situation=e['shot_type'], play_pattern=e['play_pattern'],
                                  state=STATE(diff(e['period'], e['minute'] * 60 + e['second']))))
        s, o = side[TEAM], side[opp]
        res = 'W' if gf > ga else ('D' if gf == ga else 'L')
        matches.append(dict(match_id=mid, matchweek=m['matchweek'], date=m['match_date'], opponent=opp,
                            venue='Home' if home else 'Away', label=f"MD{m['matchweek']} {'vs' if home else '@'} {opp}",
                            score=f'{gf}-{ga}', gf=gf, ga=ga, result=res, points={'W': 3, 'D': 1, 'L': 0}[res],
                            xg_for=s['xg'], xg_against=o['xg'], npxg_for=s['npxg'], npxg_against=o['npxg'],
                            shots_for=s['shots'], shots_against=o['shots'],
                            sot_for=s['sot'], sot_against=o['sot'], passes_for=s['passes'], passes_against=o['passes'],
                            pass_pct_for=s['pass_pct'], pass_pct_against=o['pass_pct'], ppda_for=s['ppda'], ppda_against=o['ppda'],
                            ppda_passes_for=s['ppda_passes'], ppda_def_for=s['ppda_def'],
                            ppda_passes_against=o['ppda_passes'], ppda_def_against=o['ppda_def'],
                            field_tilt=s['field_tilt'], prog_for=s['prog'], prog_against=o['prog']))
        # game state: minutes, non-penalty xG and shots while winning / drawing / losing
        acc = {k: Counter() for k in ('Winning', 'Drawing', 'Losing')}
        for period, start in ((1, 0), (2, 45 * 60)):
            pe = [e['minute'] * 60 + e['second'] for e in ev if e['period'] == period]
            if not pe:
                continue
            cuts = [start] + [g[1] for g in goals if g[0] == period] + [max(pe)]
            for a0, a1 in zip(cuts, cuts[1:]):
                acc[STATE(diff(period, a0 + 0.5))]['minutes'] += max(0, a1 - a0) / 60
        for x in shots:
            if x['match_id'] == mid and x['situation'] != 'Penalty':
                k = 'for' if x['side'] == 'For' else 'against'
                acc[x['state']]['npxg_' + k] += x['xg'] or 0
                acc[x['state']]['shots_' + k] += 1
                acc[x['state']]['goals_' + k] += x['is_goal']
        for k, c in acc.items():
            gstate.append(dict(match_id=mid, state=k, minutes=r(c['minutes'], 1), npxg_for=r(c['npxg_for']),
                               npxg_against=r(c['npxg_against']), shots_for=c['shots_for'], shots_against=c['shots_against'],
                               goals_for=c['goals_for'], goals_against=c['goals_against']))
        # goals from the 85th minute (clock 85:00) on, and the points they changed
        d85 = diff(2, 85 * 60)
        pts = lambda d: 3 if d > 0 else (1 if d == 0 else 0)
        late.append(dict(match_id=mid, late_for=sum(1 for g in goals if g[0] == 2 and g[1] >= 85 * 60 and g[2] > 0),
                         late_against=sum(1 for g in goals if g[0] == 2 and g[1] >= 85 * 60 and g[2] < 0),
                         diff_at_85=d85, points_at_85=pts(d85), points_final=pts(gf - ga)))
        # pass network until the first substitution
        te = [e for e in ev if e['team'] == TEAM]
        sub = next((e for e in te if e['type'] == 'Substitution'), None)
        cut = (sub['period'], sub['minute'] * 60 + sub['second']) if sub else (9, 1e9)
        ok = [e for e in te if e['type'] == 'Pass' and e['outcome'] == 'Complete' and e['pass_recipient']
              and (e['period'], e['minute'] * 60 + e['second']) < cut]
        locs = defaultdict(list); cnt = Counter(); pair = Counter()
        for e in ok:
            locs[e['player']].append((e['x'], e['y'])); locs[e['pass_recipient']].append((e['end_x'], e['end_y']))
            cnt[e['player']] += 1; pair[tuple(sorted((e['player'], e['pass_recipient'])))] += 1
        for p, l in locs.items():
            nodes.append(dict(match_id=mid, player=nm(p), short=short(p), x=r(sum(a for a, _ in l) / len(l), 1),
                              y=r(sum(b for _, b in l) / len(l), 1), passes=cnt[p], involvements=len(l)))
        for (a, b), c in pair.items():
            if c >= 3:
                edges.append(dict(match_id=mid, p1=nm(a), p2=nm(b), passes=c))
        for e in te:
            if e['x'] is None:
                continue
            if e['type'] == 'Pass':
                okp = e['outcome'] == 'Complete'
                actions.append(dict(match_id=mid, player=nm(e['player']), kind='Pass', minute=e['minute'], x=r(e['x'], 1), y=r(e['y'], 1),
                                    ex=r(e['end_x'], 1), ey=r(e['end_y'], 1), ok=int(okp),
                                    prog=int(okp and is_prog(e['x'], e['y'], e['end_x'], e['end_y'], e['pass_type']))))
            elif e['type'] in DEF_TYPES or e['type'] == 'Pressure' or (e['type'] == 'Duel' and e['duel_type'] == 'Tackle'):
                actions.append(dict(match_id=mid, player=nm(e['player']), kind=DEF_LABEL[e['type']], minute=e['minute'],
                                    x=r(e['x'], 1), y=r(e['y'], 1), ex='', ey='', ok='', prog=0))
    write('matches.csv', matches); write('shots.csv', shots); write('net_nodes.csv', nodes)
    write('net_edges.csv', edges); write('actions.csv', actions); write('gamestate.csv', gstate); write('late_goals.csv', late)

    # players, season
    mins = {row['player']: row['m'] for row in q('SELECT player, SUM(minutes) m FROM lineups WHERE team=? GROUP BY player', TEAM)}
    apps = {row['player']: row['n'] for row in q('SELECT player, COUNT(*) n FROM lineups WHERE team=? GROUP BY player', TEAM)}
    agg = defaultdict(Counter)
    passer = {row['id']: row['player'] for row in q("SELECT id, player FROM events WHERE team=? AND type='Pass' AND shot_assist=1", TEAM)}
    for e in q("SELECT * FROM events WHERE team=? AND period<=4 AND player IS NOT NULL", TEAM):
        a = agg[e['player']]
        if e['type'] == 'Shot':
            a['shots'] += 1; a['xg'] += e['shot_xg'] or 0; a['goals'] += e['outcome'] == 'Goal'
            if e['shot_type'] == 'Penalty':
                a['pens'] += 1; a['pen_goals'] += e['outcome'] == 'Goal'
            else:
                a['npxg'] += e['shot_xg'] or 0
            if e['key_pass_id'] in passer:
                agg[passer[e['key_pass_id']]]['xa'] += e['shot_xg'] or 0
                agg[passer[e['key_pass_id']]]['key_passes'] += 1
        elif e['type'] == 'Pass':
            a['passes'] += 1; a['passes_ok'] += e['outcome'] == 'Complete'
            if e['outcome'] == 'Complete' and is_prog(e['x'], e['y'], e['end_x'], e['end_y'], e['pass_type']):
                a['prog_passes'] += 1
        elif e['type'] == 'Carry' and e['end_x'] is not None and is_prog(e['x'], e['y'], e['end_x'], e['end_y'], None):
            a['prog_carries'] += 1
        elif e['type'] in DEF_TYPES or (e['type'] == 'Duel' and e['duel_type'] == 'Tackle'):
            a['def_actions'] += 1
        elif e['type'] == 'Pressure':
            a['pressures'] += 1
    pos = {row['player']: row['position'] for row in q(
        'SELECT player, position, COUNT(*) c FROM lineups WHERE team=? GROUP BY player, position ORDER BY c', TEAM)}
    players = []
    for p, a in agg.items():
        mi = mins.get(p) or 0
        if mi < 1:
            continue
        p90 = 90 / mi
        players.append(dict(player=nm(p), position=pos.get(p), apps=apps.get(p, 0), minutes=round(mi),
                            goals=a['goals'], pen_goals=a['pen_goals'], pens=a['pens'], xg=r(a['xg']), npxg=r(a['npxg']),
                            xa=r(a['xa']), shots=a['shots'], key_passes=a['key_passes'],
                            pass_pct=r(100 * a['passes_ok'] / max(1, a['passes']), 1), prog_passes=a['prog_passes'],
                            prog_carries=a['prog_carries'], def_actions=a['def_actions'], pressures=a['pressures'],
                            npxg_p90=r(a['npxg'] * p90), xa_p90=r(a['xa'] * p90), shots_p90=r(a['shots'] * p90),
                            prog_passes_p90=r(a['prog_passes'] * p90), prog_carries_p90=r(a['prog_carries'] * p90),
                            def_actions_p90=r(a['def_actions'] * p90), pressures_p90=r(a['pressures'] * p90)))
    players.sort(key=lambda x: -x['minutes'])
    write('players.csv', players)


if __name__ == '__main__':
    main()
