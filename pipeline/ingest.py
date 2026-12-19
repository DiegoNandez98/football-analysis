"""1) INGESTION
Downloads from StatsBomb Open Data (free):
  - matches, events, lineups and 360 freeze frames of one competition/season (default: Bundesliga 2023/24,
    all 34 Bayer Leverkusen matches)
  - the events of extra competitions, used only to train the expected threat (xT) model on a wider and more
    varied sample than one team's matches (default: Euro 2024 and World Cup 2022)
Idempotent: files already present are not downloaded again.

Usage:  python ingest.py [--competition 9] [--season 281] [--xt-extra 55:282,43:106] [--no-360]
"""
import argparse, json, sys, urllib.error, urllib.request
from pathlib import Path

BASE = 'https://raw.githubusercontent.com/statsbomb/open-data/master/data'
ROOT = Path(__file__).resolve().parent
RAW = ROOT / 'data' / 'raw'


def fetch(url: str, dest: Path, optional=False):
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        with urllib.request.urlopen(url, timeout=120) as r:
            dest.write_bytes(r.read())
    except urllib.error.HTTPError as e:
        if optional and e.code == 404:
            return None
        raise
    return dest


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--competition', type=int, default=9)
    ap.add_argument('--season', type=int, default=281)
    ap.add_argument('--xt-extra', default='55:282,43:106', help='competition:season pairs for the xT training sample')
    ap.add_argument('--no-360', action='store_true', help='skip the 360 freeze frames')
    a = ap.parse_args()
    sb = RAW / 'statsbomb'
    fetch(f'{BASE}/competitions.json', sb / 'competitions.json')
    mfile = fetch(f'{BASE}/matches/{a.competition}/{a.season}.json', sb / 'matches' / f'{a.competition}_{a.season}.json')
    matches = json.loads(mfile.read_text())
    n360 = 0
    for i, m in enumerate(matches, 1):
        mid = m['match_id']
        fetch(f'{BASE}/events/{mid}.json', sb / 'events' / f'{mid}.json')
        fetch(f'{BASE}/lineups/{mid}.json', sb / 'lineups' / f'{mid}.json')
        if not a.no_360 and fetch(f'{BASE}/three-sixty/{mid}.json', sb / 'three-sixty' / f'{mid}.json', optional=True):
            n360 += 1
        print(f'[{i}/{len(matches)}] {mid} ok', file=sys.stderr)
    n_xt = 0
    for pair in filter(None, a.xt_extra.split(',')):
        c, s = pair.split(':')
        xm = fetch(f'{BASE}/matches/{c}/{s}.json', sb / 'xt' / 'matches' / f'{c}_{s}.json')
        for m in json.loads(xm.read_text()):
            fetch(f'{BASE}/events/{m["match_id"]}.json', sb / 'xt' / 'events' / f'{m["match_id"]}.json')
            n_xt += 1
        print(f'xT sample {pair}: ok', file=sys.stderr)
    print(f'Ingestion done: {len(matches)} matches ({n360} with 360 frames), {n_xt} extra matches for xT, in {sb}')


if __name__ == '__main__':
    main()
