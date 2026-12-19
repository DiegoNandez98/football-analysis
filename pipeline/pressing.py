"""3e) PRESSING AND COUNTER-PRESSING
Reads data/futbol.db and writes:
  outputs/pressing_losses.csv   every open-play ball loss of both teams: where, how fast the team won the ball back,
                                and whether the opponent shot within 15 seconds
  outputs/pressing_regains.csv  every open-play ball win of both teams: where, by whom, and whether a shot followed
                                within 15 seconds
  outputs/pressures.csv         every Leverkusen pressure, with StatsBomb's counterpress flag and whether the ball was
                                won back within 5 seconds
  outputs/pressing_players.csv  per player, season: pressures, counter-pressures and ball wins per 90

Definitions (StatsBomb possessions; coordinates: the acting team attacks left to right, 120 x 80):
  Loss     = an on-ball action that gives the ball away while it stays in play: incomplete open-play pass, failed
             dribble, dispossessed, miscontrol. (Passes out of play or offside lead to a restart: no counter-press.)
  Regain   = the team's next action that shows it has the ball again (pass, carry, shot, completed dribble,
             successful recovery, interception or tackle won) in the same half. Time from StatsBomb timestamps.
             `regain_open` = 0 when that action is a restart (for example a free kick after an opponent foul).
             Event-based on purpose: StatsBomb possessions absorb quick regains, so they would hide the counter-press.
  Ball win = a possession that starts in open play right after an opponent possession. Location = its first action.
  Counter-pressure = StatsBomb's own flag: pressure applied within 5 seconds of losing the ball.
  Pressure regain  = the team starts a possession within 5 seconds of a pressure.

Usage:  python pressing.py [--team "Bayer Leverkusen"]
"""
import argparse, csv, sqlite3
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DB = ROOT / 'data' / 'futbol.db'
OUT = ROOT / 'outputs'
OPEN = ('Regular Play', 'From Counter')
WINDOW = 15  # seconds
SET_PIECES = ('Corner', 'Free Kick', 'Throw-in', 'Goal Kick', 'Kick Off')
LOSS_LABEL = {'Pass': 'Failed pass', 'Dribble': 'Failed dribble', 'Dispossessed': 'Dispossessed', 'Miscontrol': 'Miscontrol'}
WIN_OK = ('Won', 'Success In Play', 'Success Out')


def is_loss(e):
    """Ball given away while it stays in play (passes out of play or offside are restarts, not counter-press chances)."""
    if e['x'] is None or e['ts'] is None:
        return False
    if e['type'] == 'Pass':
        return e['outcome'] == 'Incomplete' and e['pass_type'] not in SET_PIECES
    return (e['type'] == 'Dribble' and e['outcome'] == 'Incomplete') or e['type'] in ('Dispossessed', 'Miscontrol')


def is_control(e):
    """An action that shows the team has the ball again."""
    t = e['type']
    return (t in ('Pass', 'Carry', 'Shot') or (t == 'Dribble' and e['outcome'] == 'Complete')
            or (t == 'Ball Recovery' and e['outcome'] == 'Success')
            or (t == 'Interception' and e['outcome'] in WIN_OK)
            or (t == 'Duel' and e['duel_type'] == 'Tackle' and e['outcome'] in WIN_OK))


def write(name, rows):
    OUT.mkdir(exist_ok=True)
    with open(OUT / name, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    print(f'{name}: {len(rows)} rows')


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--team', default='Bayer Leverkusen'); a = ap.parse_args()
    TEAM = a.team
    con = sqlite3.connect(DB); con.row_factory = sqlite3.Row
    names = {r['player']: r['nickname'] or r['player'] for r in con.execute('SELECT DISTINCT player, nickname FROM lineups')}
    nm = lambda p: names.get(p, p)
    losses, regains, pressures = [], [], []
    for (mid,) in con.execute('SELECT match_id FROM matches ORDER BY match_date').fetchall():
        ev = con.execute('SELECT * FROM events WHERE match_id=? AND period<=2 ORDER BY idx', (mid,)).fetchall()
        # possessions in order
        poss = []
        for e in ev:
            if not poss or poss[-1]['id'] != e['possession']:
                poss.append(dict(id=e['possession'], team=e['possession_team'], period=e['period'], ts=e['ts'],
                                 minute=e['minute'], pattern=e['play_pattern'], ev=[]))
            poss[-1]['ev'].append(e)
        shots = [e for e in ev if e['type'] == 'Shot']
        starts = defaultdict(list)  # team -> [(period, ts)] possession starts
        for p in poss:
            starts[p['team']].append((p['period'], p['ts']))

        def shots_after(team, period, t0):
            s = [e for e in shots if e['team'] == team and e['period'] == period and t0 <= e['ts'] <= t0 + WINDOW]
            return len(s), sum(e['shot_xg'] or 0 for e in s), sum(e['outcome'] == 'Goal' for e in s)

        # losses: on-ball actions that give the ball away while it stays in play
        teams = {e['team'] for e in ev}
        for i, e in enumerate(ev):
            if not is_loss(e):
                continue
            side = 'For' if e['team'] == TEAM else 'Against'
            opp = (teams - {e['team']}).pop()
            back = next((r for r in ev[i + 1:] if r['period'] == e['period'] and r['team'] == e['team'] and r['ts'] > e['ts'] and is_control(r)), None)
            regain_s = back['ts'] - e['ts'] if back else None
            end = e['ts'] + (min(WINDOW, regain_s) if regain_s is not None else WINDOW)
            s_ = [x for x in shots if x['team'] == opp and x['period'] == e['period'] and e['ts'] <= x['ts'] <= end]
            losses.append(dict(match_id=mid, side=side, player=nm(e['player']), action=LOSS_LABEL[e['type']], period=e['period'],
                               minute=e['minute'], x=round(e['x'], 1), y=round(e['y'], 1),
                               regain_s=round(regain_s, 1) if regain_s is not None else '',
                               regain_open=int(back is not None and back['pass_type'] not in SET_PIECES),
                               opp_shots_15=len(s_), opp_xg_15=round(sum(x['shot_xg'] or 0 for x in s_), 3),
                               opp_goals_15=sum(x['outcome'] == 'Goal' for x in s_)))
        # ball wins: possessions that start in open play right after an opponent possession
        for i, p in enumerate(poss[:-1]):
            q = poss[i + 1]
            if q['team'] == p['team'] or q['period'] != p['period'] or q['pattern'] not in OPEN:
                continue
            first = next((e for e in q['ev'] if e['team'] == q['team'] and e['x'] is not None), None)
            if first:
                n, xg, g = shots_after(q['team'], q['period'], q['ts'])
                regains.append(dict(match_id=mid, side='For' if q['team'] == TEAM else 'Against', player=nm(first['player']),
                                    action=first['type'], period=q['period'], minute=q['minute'], x=round(first['x'], 1),
                                    y=round(first['y'], 1), shots_15=n, xg_15=round(xg, 3), goals_15=g))
        for e in ev:
            if e['type'] == 'Pressure' and e['team'] == TEAM and e['x'] is not None:
                won = any(pp == e['period'] and 0 < t - e['ts'] <= 5 for pp, t in starts[TEAM])
                pressures.append(dict(match_id=mid, player=nm(e['player']), period=e['period'], minute=e['minute'],
                                      x=round(e['x'], 1), y=round(e['y'], 1), counterpress=e['counterpress'], regain_5=int(won)))
    write('pressing_losses.csv', losses); write('pressing_regains.csv', regains); write('pressures.csv', pressures)

    # players
    mins = {nm(r['player']): r['m'] for r in con.execute('SELECT player, SUM(minutes) m FROM lineups WHERE team=? GROUP BY player', (TEAM,))}
    pos = {nm(r['player']): r['position'] for r in con.execute(
        'SELECT player, position, COUNT(*) c FROM lineups WHERE team=? GROUP BY player, position ORDER BY c', (TEAM,))}
    c = defaultdict(Counter)
    for p in pressures:
        k = c[p['player']]
        k['pressures'] += 1; k['counterpress'] += p['counterpress']; k['opp_half'] += p['x'] >= 60; k['regain_5'] += p['regain_5']
    for r in regains:
        if r['side'] == 'For':
            k = c[r['player']]
            k['wins'] += 1; k['wins_opp_half'] += r['x'] >= 60; k['wins_shot'] += r['shots_15'] > 0
    rows = []
    for pl, k in c.items():
        m = mins.get(pl) or 0
        if m < 1:
            continue
        f = 90 / m
        rows.append(dict(player=pl, position=pos.get(pl), minutes=round(m), pressures=k['pressures'],
                         pressures_p90=round(k['pressures'] * f, 2), counterpress_p90=round(k['counterpress'] * f, 2),
                         opp_half_pct=round(100 * k['opp_half'] / k['pressures'], 1) if k['pressures'] else None,
                         regain_5_pct=round(100 * k['regain_5'] / k['pressures'], 1) if k['pressures'] else None,
                         wins_p90=round(k['wins'] * f, 2), wins_opp_half_p90=round(k['wins_opp_half'] * f, 2),
                         wins_to_shot=k['wins_shot']))
    rows.sort(key=lambda r: -r['minutes'])
    write('pressing_players.csv', rows)


if __name__ == '__main__':
    main()
