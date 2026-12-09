"""1) INGESTION
Downloads matches, events and lineups of one competition/season from StatsBomb Open Data
(free) and copies the local FBref / goalkeeper CSVs. Idempotent: files already present are not
downloaded again.

Usage:  python ingest.py [--competition 9] [--season 281] [--csv-dir PATH]
Default: Bundesliga 2023/24 (all 34 Bayer Leverkusen matches).
"""
import argparse, json, shutil, sys, urllib.request
from pathlib import Path

BASE = 'https://raw.githubusercontent.com/statsbomb/open-data/master/data'
ROOT = Path(__file__).resolve().parent
RAW = ROOT / 'data' / 'raw'
LOCAL_CSV = ['radars.csv', 'pizza_tutorial.csv', 'beeswarmTutorial.csv', 'Excel-Porteros.csv']

def fetch(url: str, dest: Path) -> Path:
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(url, timeout=60) as r:
        dest.write_bytes(r.read())
    return dest

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--competition', type=int, default=9)
    ap.add_argument('--season', type=int, default=281)
    ap.add_argument('--csv-dir', default=None, help='folder with the FBref / goalkeeper CSVs')
    a = ap.parse_args()
    sb = RAW / 'statsbomb'
    fetch(f'{BASE}/competitions.json', sb / 'competitions.json')
    mfile = fetch(f'{BASE}/matches/{a.competition}/{a.season}.json', sb / 'matches' / f'{a.competition}_{a.season}.json')
    matches = json.loads(mfile.read_text())
    for i, m in enumerate(matches, 1):
        mid = m['match_id']
        fetch(f'{BASE}/events/{mid}.json', sb / 'events' / f'{mid}.json')
        fetch(f'{BASE}/lineups/{mid}.json', sb / 'lineups' / f'{mid}.json')
        print(f'[{i}/{len(matches)}] {mid} ok', file=sys.stderr)
    if a.csv_dir:
        dst = RAW / 'fbref'; dst.mkdir(parents=True, exist_ok=True)
        for f in LOCAL_CSV:
            src = Path(a.csv_dir) / f
            if src.exists():
                shutil.copy(src, dst / f)
    print(f'Ingestion done: {len(matches)} matches in {sb}')

if __name__ == '__main__':
    main()
