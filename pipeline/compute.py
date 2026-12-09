"""3) COMPUTATION
Reads data/futbol.db and computes the tables the dashboard draws (outputs/*.csv).
Tables:
  matches.csv      results + team metrics per match (xG, shots, PPDA, field tilt, progressive passes)
  shots.csv        shots with xG and coordinates (shot map, xG by 15-minute block)
  net_nodes.csv    average position and pass volume per player until the first substitution
  net_edges.csv    passer-receiver pairs with >= 3 completed passes
  actions.csv      the team's passes and defensive actions
  players.csv      team players, season: minutes, goals, xG, xA, progressive and defensive actions per 90
  scouting.csv     FBref Premier League 2020/21 tables merged per player
  goalkeepers.csv  goalkeeper sample (Excel-Porteros.csv)

Definitions:
  PPDA         = opponent passes in their own 60% of the pitch / our defensive actions (tackles, interceptions, fouls) there.
                 Lower = more intense pressing.
  Field tilt   = share of final-third passes played by us (territorial dominance).
  Progressive  = completed pass that moves the ball at least 25% closer to goal (corners excluded).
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

    matches, shots, nodes, edges, actions = [], [], [], [], []
    for m in q('SELECT * FROM matches WHERE ? IN (home_team, away_team) ORDER BY match_date', TEAM):
        mid = m['match_id']; home = m['home_team'] == TEAM
        opp = m['away_team'] if home else m['home_team']
        gf, ga = (m['home_score'], m['away_score']) if home else (m['away_score'], m['home_score'])
        ev = q('SELECT * FROM events WHERE match_id=? AND period<=4 ORDER BY idx', mid)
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
            side[t] = dict(xg=r(sum(e['shot_xg'] or 0 for e in sh)), shots=len(sh),
                           sot=sum(1 for e in sh if e['outcome'] in ('Goal', 'Saved', 'Saved To Post')),
                           passes=len(ps), pass_pct=r(100 * sum(1 for e in ps if e['outcome'] == 'Complete') / max(1, len(ps)), 1),
                           ppda=r(build / max(1, dfa), 1), field_tilt=r(100 * ft / max(1, ft + oft), 1),
                           prog=sum(1 for e in ps if e['outcome'] == 'Complete' and is_prog(e['x'], e['y'], e['end_x'], e['end_y'], e['pass_type'])))
            for e in sh:
                shots.append(dict(match_id=mid, side='For' if t == TEAM else 'Against', team=t, player=nm(e['player']),
                                  minute=e['minute'], x=e['x'], y=e['y'], xg=r(e['shot_xg'], 3), outcome=e['outcome'],
                                  is_goal=int(e['outcome'] == 'Goal'), situation=e['shot_type']))
        s, o = side[TEAM], side[opp]
        res = 'W' if gf > ga else ('D' if gf == ga else 'L')
        matches.append(dict(match_id=mid, matchweek=m['matchweek'], date=m['match_date'], opponent=opp,
                            venue='Home' if home else 'Away', label=f"MD{m['matchweek']} {'vs' if home else '@'} {opp}",
                            score=f'{gf}-{ga}', gf=gf, ga=ga, result=res, points={'W': 3, 'D': 1, 'L': 0}[res],
                            xg_for=s['xg'], xg_against=o['xg'], shots_for=s['shots'], shots_against=o['shots'],
                            sot_for=s['sot'], sot_against=o['sot'], passes_for=s['passes'], passes_against=o['passes'],
                            pass_pct_for=s['pass_pct'], pass_pct_against=o['pass_pct'], ppda_for=s['ppda'], ppda_against=o['ppda'],
                            field_tilt=s['field_tilt'], prog_for=s['prog'], prog_against=o['prog']))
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
    write('net_edges.csv', edges); write('actions.csv', actions)

    # players, season
    mins = {row['player']: row['m'] for row in q('SELECT player, SUM(minutes) m FROM lineups WHERE team=? GROUP BY player', TEAM)}
    apps = {row['player']: row['n'] for row in q('SELECT player, COUNT(*) n FROM lineups WHERE team=? GROUP BY player', TEAM)}
    agg = defaultdict(Counter)
    passer = {row['id']: row['player'] for row in q("SELECT id, player FROM events WHERE team=? AND type='Pass' AND shot_assist=1", TEAM)}
    for e in q("SELECT * FROM events WHERE team=? AND period<=4 AND player IS NOT NULL", TEAM):
        a = agg[e['player']]
        if e['type'] == 'Shot':
            a['shots'] += 1; a['xg'] += e['shot_xg'] or 0; a['goals'] += e['outcome'] == 'Goal'
            if e['key_pass_id'] in passer:
                agg[passer[e['key_pass_id']]]['xa'] += e['shot_xg'] or 0
                agg[passer[e['key_pass_id']]]['key_passes'] += 1
        elif e['type'] == 'Pass':
            a['passes'] += 1; a['passes_ok'] += e['outcome'] == 'Complete'
            if e['outcome'] == 'Complete' and is_prog(e['x'], e['y'], e['end_x'], e['end_y'], e['pass_type']):
                a['prog_passes'] += 1
        elif e['type'] == 'Carry' and e['end_x'] is not None and e['end_x'] - e['x'] >= 10 and e['end_x'] >= 60:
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
                            goals=a['goals'], xg=r(a['xg']), xa=r(a['xa']), shots=a['shots'], key_passes=a['key_passes'],
                            pass_pct=r(100 * a['passes_ok'] / max(1, a['passes']), 1), prog_passes=a['prog_passes'],
                            prog_carries=a['prog_carries'], def_actions=a['def_actions'], pressures=a['pressures'],
                            xg_p90=r(a['xg'] * p90), xa_p90=r(a['xa'] * p90), shots_p90=r(a['shots'] * p90),
                            prog_passes_p90=r(a['prog_passes'] * p90), prog_carries_p90=r(a['prog_carries'] * p90),
                            def_actions_p90=r(a['def_actions'] * p90), pressures_p90=r(a['pressures'] * p90)))
    players.sort(key=lambda x: -x['minutes'])
    write('players.csv', players)

    # FBref scouting: merge the three tables per player+squad
    sc = {}
    for row in q('SELECT * FROM fbref_shooting'):
        sc[(row['Player'], row['Squad'])] = dict(player=row['Player'], pos=row['Pos'], squad=row['Squad'], age=str(row['Age']).split('-')[0],
            nineties=row['90s'], goals=row['Gls'], shots_p90=row['Sh_per_90'], sot_p90=row['SoT_per_90'], sot_pct=row['SoT_pct'],
            g_per_sh=row['G_per_Sh'], npxg=row['npxG'], npxg_per_sh=row['npxG_per_Sh'], np_g_minus_xg=row['np_G_minus_xG'], dist=row['Dist'])
    for row in q('SELECT * FROM fbref_defense'):
        d = sc.setdefault((row['Player'], row['Squad']), dict(player=row['Player'], pos=row['Pos'], squad=row['Squad'], nineties=row['90s']))
        d.update(tackles=row['Tackles'], tkl_won=row['Tkls_Won'], tkl_vs_drib=row['Tkls_vs_Dribbles'], dribbled_past=row['Dribbled_Past'],
                 succ_press=row['Successful_Pressures'], att3_press=row['Att_3rd_Press'], blocks=row['Blocks'],
                 interceptions=row['Interceptions'], clearances=row['Clearances'])
    for row in q('SELECT * FROM fbref_progression'):
        d = sc.get((row['Player'], row['Squad']))
        if d and row['90s']:
            d['prog_p90'] = r(row['Prog'] / row['90s'])
    cols = ['player', 'pos', 'squad', 'age', 'nineties', 'goals', 'shots_p90', 'sot_p90', 'sot_pct', 'g_per_sh', 'npxg', 'npxg_per_sh',
            'np_g_minus_xg', 'dist', 'tackles', 'tkl_won', 'tkl_vs_drib', 'dribbled_past', 'succ_press', 'att3_press', 'blocks',
            'interceptions', 'clearances', 'prog_p90']
    scout = [{c: d.get(c) for c in cols} for d in sc.values()]
    for d in scout:
        if d['npxg'] is not None and d['nineties']:
            d['npxg_p90'] = r(d['npxg'] / d['nineties'])
        else:
            d['npxg_p90'] = None
    write('scouting.csv', scout)
    gk = [dict(player=row['Jugador'], passes_p90=row['Pases_per_90'], long_p90=row['Pases_largos_per_90'],
               fwd_p90=row['Pases_hacia_adelante_per_90'], prog_p90=row['Pases_progresivos_per_90'],
               shots_against_p90=row['Remates_en_contra_per_90'], xga_p90=row['xG_en_contra_per_90'],
               ga_p90=row['Goles_recibidos_per_90'], prevented_p90=row['Goles_evitados_per_90'], exits_p90=row['Salidas_per_90'])
          for row in q('SELECT * FROM goalkeepers')]
    write('goalkeepers.csv', gk)

if __name__ == '__main__':
    main()
