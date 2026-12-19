"""2) DATABASE
Loads the raw data into a single SQLite file (data/futbol.db).
Tables: matches, lineups (with minutes), events (flattened: coordinates, outcome, xG...),
xt_events (passes, carries and shots of the extra competitions, used only to train the xT model).
Events keep StatsBomb's counterpress flag and the time within the period in seconds (ts).

Usage:  python build_db.py
"""
import json, sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RAW = ROOT / 'data' / 'raw'
DB = ROOT / 'data' / 'futbol.db'

EVENT_COLS = ['id', 'match_id', 'idx', 'period', 'minute', 'second', 'type', 'team', 'player', 'position',
              'possession', 'possession_team', 'play_pattern', 'x', 'y', 'end_x', 'end_y', 'outcome',
              'pass_type', 'pass_recipient', 'pass_height', 'pass_cross', 'shot_xg', 'shot_type', 'body_part',
              'duel_type', 'under_pressure', 'duration', 'key_pass_id', 'shot_assist', 'counterpress', 'ts']

def g(d, *path):
    for p in path:
        if not isinstance(d, dict) or p not in d:
            return None
        d = d[p]
    return d

def flat(e, mid):
    t = e['type']['name']
    sub = {'Pass': 'pass', 'Shot': 'shot', 'Carry': 'carry', 'Duel': 'duel', 'Dribble': 'dribble',
           'Interception': 'interception', 'Goal Keeper': 'goalkeeper', 'Clearance': 'clearance'}.get(t)
    d = e.get(sub, {}) if sub else {}
    loc = e.get('location') or [None, None]
    end = d.get('end_location') or [None, None]
    outcome = g(d, 'outcome', 'name')
    if t == 'Pass' and outcome is None:
        outcome = 'Complete'
    if t == 'Ball Recovery':
        outcome = 'Failed' if (e.get('ball_recovery') or {}).get('recovery_failure') else 'Success'
    return dict(id=e['id'], match_id=mid, idx=e['index'], period=e['period'], minute=e['minute'], second=e['second'],
                type=t, team=e['team']['name'], player=g(e, 'player', 'name'), position=g(e, 'position', 'name'),
                possession=e.get('possession'), possession_team=g(e, 'possession_team', 'name'),
                play_pattern=g(e, 'play_pattern', 'name'), x=loc[0], y=loc[1], end_x=end[0], end_y=end[1],
                outcome=outcome, pass_type=g(d, 'type', 'name') if t == 'Pass' else None,
                pass_recipient=g(d, 'recipient', 'name'), pass_height=g(d, 'height', 'name'),
                pass_cross=int(bool(d.get('cross'))) if t == 'Pass' else None,
                shot_xg=d.get('statsbomb_xg'), shot_type=g(d, 'type', 'name') if t == 'Shot' else None,
                body_part=g(d, 'body_part', 'name'), duel_type=g(d, 'type', 'name') if t == 'Duel' else None,
                under_pressure=int(bool(e.get('under_pressure'))), duration=e.get('duration'),
                key_pass_id=d.get('key_pass_id') if t == 'Shot' else None,
                shot_assist=int(bool(d.get('shot_assist') or d.get('goal_assist'))) if t == 'Pass' else None,
                counterpress=int(bool(e.get('counterpress'))), ts=clock_s(e.get('timestamp')))

def clock_s(ts):
    """'00:01:23.456' (time within the period) -> 83.456 seconds"""
    if not ts:
        return None
    h, m, sec = ts.split(':')
    return int(h) * 3600 + int(m) * 60 + float(sec)

def to_min(clock, end):
    """'67:12' -> 67.2 ; None (until the end) -> end"""
    if not clock:
        return end
    mm, ss = clock.split(':')
    return int(mm) + int(ss) / 60

def main():
    DB.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB)
    sb = RAW / 'statsbomb'
    con.executescript('''
    DROP TABLE IF EXISTS matches; DROP TABLE IF EXISTS events; DROP TABLE IF EXISTS lineups; DROP TABLE IF EXISTS xt_events;
    DROP TABLE IF EXISTS fbref_shooting; DROP TABLE IF EXISTS fbref_defense; DROP TABLE IF EXISTS fbref_progression; DROP TABLE IF EXISTS goalkeepers;
    CREATE TABLE matches (match_id INTEGER PRIMARY KEY, competition TEXT, season TEXT, match_date TEXT, matchweek INTEGER,
        home_team TEXT, away_team TEXT, home_score INTEGER, away_score INTEGER, stadium TEXT, referee TEXT);
    CREATE TABLE lineups (match_id INTEGER, team TEXT, player TEXT, nickname TEXT, jersey INTEGER, position TEXT, starter INTEGER, minutes REAL);
    ''')
    con.execute(f'CREATE TABLE events ({", ".join(EVENT_COLS)})')
    n_ev = 0
    for mf in sorted((sb / 'matches').glob('*.json')):
        for m in json.loads(mf.read_text()):
            mid = m['match_id']
            con.execute('INSERT INTO matches VALUES (?,?,?,?,?,?,?,?,?,?,?)', (
                mid, m['competition']['competition_name'], m['season']['season_name'], m['match_date'], m.get('match_week'),
                m['home_team']['home_team_name'], m['away_team']['away_team_name'], m['home_score'], m['away_score'],
                g(m, 'stadium', 'name'), g(m, 'referee', 'name')))
            ev = json.loads((sb / 'events' / f'{mid}.json').read_text())
            rows = [flat(e, mid) for e in ev]
            con.executemany(f'INSERT INTO events VALUES ({",".join("?"*len(EVENT_COLS))})', [[r[c] for c in EVENT_COLS] for r in rows])
            n_ev += len(rows)
            lu = sb / 'lineups' / f'{mid}.json'
            end = max(e['minute'] + e['second'] / 60 for e in ev if e['period'] <= 4)  # match end (min)
            if lu.exists():
                for t in json.loads(lu.read_text()):
                    for p in t['lineup']:
                        if not p['positions']:
                            continue  # unused substitute
                        mins = sum(to_min(q.get('to'), end) - to_min(q.get('from'), end) for q in p['positions'])
                        pos = p['positions'][0]
                        con.execute('INSERT INTO lineups VALUES (?,?,?,?,?,?,?,?)', (mid, t['team_name'], p['player_name'], p.get('player_nickname'),
                                    p['jersey_number'], pos.get('position'), int(pos.get('start_reason') == 'Starting XI'), round(mins, 1)))
    con.executescript('CREATE INDEX ix_ev_match ON events(match_id, team, type); CREATE INDEX ix_lu ON lineups(match_id, player);')
    con.execute(f'CREATE TABLE xt_events ({", ".join(EVENT_COLS)})')
    n_xt = 0
    for ef in sorted((sb / 'xt' / 'events').glob('*.json')):
        rows = [flat(e, int(ef.stem)) for e in json.loads(ef.read_text()) if e['type']['name'] in ('Pass', 'Carry', 'Shot')]
        con.executemany(f'INSERT INTO xt_events VALUES ({",".join("?"*len(EVENT_COLS))})', [[r[c] for c in EVENT_COLS] for r in rows])
        n_xt += 1
    con.commit()
    print(f'DB: {DB}  events={n_ev}  matches={con.execute("select count(*) from matches").fetchone()[0]}  xT sample matches={n_xt}')

if __name__ == '__main__':
    main()
