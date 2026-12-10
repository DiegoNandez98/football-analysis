"""Football Analysis: Leverkusen 2023/24 team analysis and Premier League scouting.

Team analysis of Bayer Leverkusen 2023/24 (StatsBomb Open Data) and player scouting
(FBref, Premier League 2020/21). Data in ./data is produced by the scripts in ./pipeline.
Run:  streamlit run app.py
"""
import math
from pathlib import Path

import pandas as pd
import streamlit as st

import charts as C

st.set_page_config(page_title='Football Analysis · Leverkusen 23/24 & Premier League scouting', page_icon='⚽', layout='wide', initial_sidebar_state='auto')
DATA = Path(__file__).parent / 'data'
CFG = {'displayModeBar': False}

st.markdown("""
<style>
.block-container {max-width: 1200px; padding-top: 2rem;}
h1 {font-weight: 500; letter-spacing: -0.01em;}
.sub {color: #6b7178; font-size: 0.88rem; margin-top: -0.6rem; margin-bottom: 0.4rem;}
.lead {color: #5f6368; font-size: 1.05rem;}
[data-testid="stMetricValue"] {font-size: 1.7rem;}
@media (max-width: 640px) {
  h1 {font-size: 1.7rem !important; line-height: 1.2 !important;}
  .block-container {padding-left: 0.8rem; padding-right: 0.8rem; padding-top: 1rem;}
  [data-testid="stMetricValue"] {font-size: 1.4rem;}
}
</style>
""", unsafe_allow_html=True)


@st.cache_data
def load():
    return {f.stem: pd.read_csv(f) for f in DATA.glob('*.csv')}


D = load()
M = D['matches'].sort_values('matchweek')


def r1(v):
    """Round half up to one decimal (72.65 -> 72.7), as in the HTML dashboard."""
    return f'{math.floor(v * 10 + 0.5 + 1e-6) / 10:.1f}'


def card(title, sub=None):
    st.markdown(f'#### {title}')
    if sub:
        st.markdown(f'<p class="sub">{sub}</p>', unsafe_allow_html=True)


# Phones get shorter pitch charts (a fixed-height pitch leaves empty space on a narrow screen) and smaller margins.
_UA = st.context.headers.get('User-Agent', '') if hasattr(st, 'context') else ''
MOBILE = any(k in _UA for k in ('Mobi', 'Android', 'iPhone'))


def show(fig):
    fig.update_layout(dragmode=False)  # no accidental zoom or pan while scrolling on a touch screen
    if MOBILE:
        if fig.layout.yaxis.scaleanchor == 'x':  # pitch
            fig.update_layout(height=250 + (80 if fig.layout.showlegend else 0))
        elif any(t.type in ('barpolar', 'scatterpolar') for t in fig.data):
            fig.update_layout(height=360, margin=dict(l=85, r=85, t=30, b=40))
        if fig.layout.xaxis.ticktext and len(fig.layout.xaxis.ticktext) > 8:
            fig.update_xaxes(tickvals=fig.layout.xaxis.tickvals[::2], ticktext=fig.layout.xaxis.ticktext[::2])
    st.plotly_chart(fig, width='stretch', config=CFG)


def box():
    """Bordered card; cards side by side in a row get the same height."""
    return st.container(border=True, height='stretch')


# ------------------------------------------------------------------ sidebar menu
with st.sidebar:
    st.markdown('### Football Analysis')
    st.caption('Event data, metrics and scouting, built in Python.')
    area = st.radio('Page', ['Team analysis · Leverkusen', 'Player scouting · Premier League'], label_visibility='collapsed')
    st.divider()
    st.caption('Data: StatsBomb Open Data (Bundesliga 2023/24), FBref (Premier League 2020/21).')
    st.caption('[Code on GitHub](https://github.com/DiegoNandez98/football-analysis)')

# ================================================================== TEAM
if area.startswith('Team'):
    rec = f"{(M.result == 'W').sum()}W {(M.result == 'D').sum()}D {(M.result == 'L').sum()}L"
    st.title('Bayer Leverkusen · Bundesliga 2023/24')
    st.markdown(f'<p class="lead">Unbeaten champions: <b>{rec}</b>, <b>{M.points.sum()}</b> points, '
                f'<b>{r1(M.xg_for.sum())}</b> xG created against <b>{r1(M.xg_against.sum())}</b> conceded across 34 league matches.</p>',
                unsafe_allow_html=True)
    t_season, t_match, t_players = st.tabs(['Season', 'Match by match', 'Players'])

    # -------------------------------------------------------------- season
    with t_season:
        k = st.columns(5)
        k[0].metric('Points', f'{M.points.sum()}', help='34 matchdays')
        k[1].metric('Goals for / against', f'{M.gf.sum()} / {M.ga.sum()}')
        k[2].metric('xG for / against', f'{r1(M.xg_for.sum())} / {r1(M.xg_against.sum())}', help='Expected goals, StatsBomb model')
        k[3].metric('Pressing (PPDA)', f'{r1(M.ppda_for.mean())}', help='Season average. Lower = more intense pressing')
        k[4].metric('Field tilt', f'{r1(M.field_tilt.mean())}%', help='Share of final-third passes')

        with box():
            card('Chances created vs conceded, every matchday', 'Bars above zero: Leverkusen xG. Below: opponent xG. Dots: actual goals.')
            show(C.xg_trend(M))
        c1, c2 = st.columns(2)
        with c1, box():
            card('Pressing intensity (PPDA)', 'Opponent passes allowed per defensive action. Dashed line: season average.')
            show(C.line_trend(M, 'ppda_for', 'PPDA', M.ppda_for.mean(), f'avg {r1(M.ppda_for.mean())}'))
        with c2, box():
            card('Territorial control (field tilt)', "Above 50%, the match was played mostly in the opponent's half.")
            show(C.line_trend(M, 'field_tilt', 'Field tilt', 50, '50%', [0, 100], '%'))
        with box():
            card('Fixtures and results')
            tbl = M[['matchweek', 'date', 'opponent', 'venue', 'result', 'score', 'xg_for', 'xg_against', 'shots_for',
                     'shots_against', 'ppda_for', 'field_tilt']].rename(columns={
                'matchweek': 'MD', 'date': 'Date', 'opponent': 'Opponent', 'venue': 'Venue', 'result': 'W/D/L', 'score': 'Score',
                'xg_for': 'xG', 'xg_against': 'xGA', 'shots_for': 'Shots', 'shots_against': 'Shots against', 'ppda_for': 'PPDA',
                'field_tilt': 'Field tilt %'})
            st.dataframe(tbl, hide_index=True, width='stretch', height=35 * 35 + 3)

    # -------------------------------------------------------------- match
    with t_match:
        opts = {f"MD{r.matchweek} · {'Leverkusen – ' + r.opponent if r.venue == 'Home' else r.opponent + ' – Leverkusen'} "
                f"({r.score if r.venue == 'Home' else '-'.join(r.score.split('-')[::-1])})": r.match_id for r in M.itertuples()}
        label = st.selectbox('Match', list(opts), index=len(opts) - 1)
        mid = opts[label]
        r = M[M.match_id == mid].iloc[0]
        sh = D['shots'][D['shots'].match_id == mid]
        mo = D['momentum'][D['momentum'].match_id == mid]
        acts = D['actions'][D['actions'].match_id == mid]

        with box():
            card('Match overview')
            st.markdown(f"<h3 style='text-align:center;margin:0'>Leverkusen {r.gf} – {r.ga} {r.opponent}</h3>"
                        f"<p class='sub' style='text-align:center;margin-top:4px'>Matchday {r.matchweek} · {r.date} · {r.venue} · "
                        f"Leverkusen field tilt {r.field_tilt:.1f}%</p>", unsafe_allow_html=True)
            show(C.compare(r))
        c1, c2 = st.columns(2)
        with c1, box():
            card('xG flow', 'Cumulative xG through the match. Each step is a shot; filled circles are goals.')
            show(C.xg_flow(sh, r.opponent))
        with c2, box():
            card('Who deserved to score, 15 minutes at a time', 'xG produced by each team in every 15-minute block.')
            show(C.xg_by_block(sh, r.opponent))
        with box():
            card('Match momentum: who was on top, minute by minute',
                 'Danger created by moving the ball into more threatening zones (expected threat, xT), smoothed minute by minute. '
                 'Blue bars: Leverkusen on top. Orange: opponent on top. Dots mark goals; dotted line is half time.')
            show(C.momentum(mo, r.opponent))
        c1, c2 = st.columns(2)
        with c1, box():
            card('Initiative every 15 minutes', 'Share of the total threat (xT) created by each team in each block. Above 50% Leverkusen had more initiative.')
            fig, rows = C.initiative(mo)
            show(fig)
            ok = [x for x in rows if x[3] is not None]
            if ok:
                best, worst = max(ok, key=lambda x: x[3]), min(ok, key=lambda x: x[3])
                st.caption(f'Most initiative: {best[0]} ({best[3]:.0f}%). Least: {worst[0]} ({worst[3]:.0f}%).')
        with c2, box():
            card('What is xT (expected threat)?',
                 'xT measures how dangerous it is to have the ball in a given zone: the chance that a possession there ends in a goal. '
                 'A pass or carry from a pale zone to a dark one "adds" xT, even if no shot follows. Summing what each team adds '
                 'minute by minute gives the momentum above. Hover a zone for its value.')
            show(C.xt_grid(D['xt_grid']))
        with box():
            card('Where Leverkusen win and lose the ball',
                 'Share of balls won (recoveries, interceptions, tackles) or lost (failed passes and dribbles, dispossessions, '
                 'miscontrols) per zone. The zone with most actions is outlined. Leverkusen attack left to right.')
            a, b = st.columns(2)
            kind = a.segmented_control('Balls', ['Won', 'Lost'], default='Won', key='to_kind') or 'Won'
            scope = b.segmented_control('Scope', ['This match', 'Whole season'], default='This match', key='to_scope') or 'This match'
            to = D['turnovers']
            to = to[(to.kind == kind) & ((to.match_id == mid) if scope == 'This match' else True)]

            def hv(cell, n, tot):
                parts = cell.action.value_counts()
                return f'{int(n)} balls {kind.lower()} ({100 * n / (tot or 1):.0f}%)<br>' + '<br>'.join(f'{k}: {v}' for k, v in parts.items())
            show(C.zone_grid(to, 'x', 'y', C.BLUE if kind == 'Won' else C.ORANGE, outline_max=True, hover_fn=hv))
            if len(to):
                third = pd.cut(to.x, [-1, 40, 80, 121], labels=['own third', 'middle third', 'final third']).value_counts(normalize=True)
                st.caption(f'{len(to)} balls {kind.lower()} · most in the {third.idxmax()} ({100 * third.max():.0f}%)')
        c1, c2 = st.columns(2)
        with c1, box():
            card('Shot map', 'Leverkusen attack right, the opponent left. Size = xG, filled = goal.')
            show(C.shot_map(sh))
        with c2, box():
            card('Pass network', 'Average positions and links with 3+ completed passes, until the first substitution.')
            show(C.pass_network(D['net_nodes'][D['net_nodes'].match_id == mid], D['net_edges'][D['net_edges'].match_id == mid]))
        c1, c2 = st.columns(2)
        with c1, box():
            card('Where passes start and land', 'Share of Leverkusen completed passes per zone.')
            zm = st.segmented_control('Zones', ['Start', 'End', 'Progressive only'], default='Start', key='zones') or 'Start'
            ps = acts[(acts.kind == 'Pass') & (acts.ok == 1)]
            if zm == 'Progressive only':
                ps = ps[ps.prog == 1]
            show(C.zone_grid(ps, 'ex' if zm == 'End' else 'x', 'ey' if zm == 'End' else 'y', C.BLUE))
            st.caption(f'{len(ps)} passes · attacking →')
        with c2, box():
            da = acts[~acts.kind.isin(['Pass', 'Pressure'])]
            h = da.x.mean() * 105 / 120 if len(da) else float('nan')
            card('Defensive block', f'Tackles, interceptions, recoveries, blocks, clearances and fouls. Dashed line: average height, {h:.1f} m from own goal.')
            show(C.defence(da))
        with box():
            card('Player action area', "Heat map of a player's passes, defensive actions and pressures, with the area that contains them.")
            order = acts.player.value_counts().index.tolist()
            pl = st.selectbox('Player', order)
            pa = acts[acts.player == pl]
            _, mid_col, _ = st.columns([1, 4, 1])
            with mid_col:
                show(C.player_area(pa))
            np_ = (pa.kind == 'Pass').sum()
            st.caption(f'{np_} passes · {len(pa) - np_} defensive actions/pressures · attacking →')

    # -------------------------------------------------------------- players
    with t_players:
        P = D['players']
        with box():
            card('Who creates and who finishes', 'xG and xA per 90 minutes, outfield players with 900+ minutes. Circle size = minutes played.')
            show(C.xgxa(P[(P.minutes >= 900) & (P.position != 'Goalkeeper')]))
        with box():
            card('Squad season numbers')
            st.dataframe(P[['player', 'position', 'apps', 'minutes', 'goals', 'xg', 'xa', 'xg_p90', 'xa_p90', 'prog_passes_p90',
                            'prog_carries_p90', 'def_actions_p90', 'pressures_p90', 'pass_pct']].rename(columns={
                'player': 'Player', 'position': 'Main position', 'apps': 'Apps', 'minutes': 'Minutes', 'goals': 'Goals', 'xg': 'xG',
                'xa': 'xA', 'xg_p90': 'xG/90', 'xa_p90': 'xA/90', 'prog_passes_p90': 'Prog. passes/90', 'prog_carries_p90': 'Prog. carries/90',
                'def_actions_p90': 'Def. actions/90', 'pressures_p90': 'Pressures/90', 'pass_pct': 'Pass %'}),
                hide_index=True, width='stretch')

# ================================================================== SCOUTING
else:
    S = D['scouting']
    st.title('Player scouting · Premier League 2020/21')
    st.markdown('<p class="lead">Each player is measured per 90 minutes against peers in the same position and league, above a '
                'minimum playing time. FBref data, independent of the Leverkusen analysis.</p>', unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    with c1, box():
        card('Defender profile', 'Percentile against defenders with 10+ full matches. "Dribbled past" is inverted: higher = beaten less often.')
        dfs = S[S.pos.fillna('').str.startswith('DF') & (S.nineties >= 10) & S.tackles.notna()].sort_values('player')
        names = (dfs.player + ' (' + dfs.squad + ')').tolist()
        default = next((i for i, n in enumerate(names) if n.startswith('Trent Alexander-Arnold')), 0)
        pick = st.selectbox('Defender', names, index=default)
        row = dfs.iloc[names.index(pick)]
        PIZZA = [('tackles', 'Tackles', False), ('tkl_won', 'Tackles won', False), ('tkl_vs_drib', 'Dribblers tackled', False),
                 ('dribbled_past', 'Dribbled past', True), ('succ_press', 'Successful pressures', False),
                 ('att3_press', 'Final-third pressures', False), ('blocks', 'Blocks', False), ('interceptions', 'Interceptions', False),
                 ('clearances', 'Clearances', False)]
        fig, _ = C.pizza(row, dfs, PIZZA)
        show(fig)
        st.caption(f'{row.player} · {row.squad} · {row.nineties:.1f} full matches')
    with c2, box():
        card('Striker head-to-head', 'Each axis runs from the lowest to the highest value among forwards with 6.5+ full matches. '
             'Shot distance inverted: further out = shoots closer to goal.')
        fws = S[S.pos.fillna('').str.startswith('FW') & (S.nineties >= 6.5) & S.shots_p90.notna()].sort_values('player')
        fn = (fws.player + ' (' + fws.squad + ')').tolist()
        ia = next((i for i, n in enumerate(fn) if n.startswith('Tammy Abraham')), 0)
        ib = next((i for i, n in enumerate(fn) if n.startswith('Timo Werner')), 1)
        x1, x2 = st.columns(2)
        pa_ = x1.selectbox('Striker A', fn, index=ia)
        pb_ = x2.selectbox('Striker B', fn, index=ib)
        RADAR = [('npxg_p90', 'npxG/90', False), ('shots_p90', 'Shots/90', False), ('sot_p90', 'On target/90', False),
                 ('sot_pct', 'On target %', False), ('g_per_sh', 'Goals/shot', False), ('npxg_per_sh', 'npxG/shot', False),
                 ('np_g_minus_xg', 'Goals − xG (np)', False), ('dist', 'Shot distance', True)]
        show(C.radar([fws.iloc[fn.index(pa_)], fws.iloc[fn.index(pb_)]], fws, RADAR, [pa_, pb_]))
    with box():
        card('Ball progression across the league', 'Progressive passes per 90. Each dot is an outfield player with 6.5+ full matches; the selected one is highlighted.')
        of = S[(S.pos != 'GK') & (S.nineties >= 6.5) & S.prog_p90.notna()]
        on = sorted(of.player.unique())
        bee = st.selectbox('Player', on, index=on.index('Thiago Alcántara') if 'Thiago Alcántara' in on else 0)
        show(C.beeswarm(of, 'prog_p90', bee, 'Progressive passes per 90 →'))
    with box():
        card('Goalkeepers: direct or build-up?', 'Total passes vs long passes per 90. Top left: more direct. Bottom right: build from the back. '
             'Dashed lines: averages. Separate goalkeeper sample, not limited to the Premier League (the source file does not state league or season).')
        G = D['goalkeepers'].dropna(subset=['passes_p90', 'long_p90'])
        show(C.gk_scatter(G))

# ------------------------------------------------------------------ method
with st.expander('Method, definitions and sources'):
    st.markdown("""
**Team analysis · Bayer Leverkusen 2023/24** — [StatsBomb Open Data](https://github.com/statsbomb/open-data), 1. Bundesliga 2023/24 (competition 9, season 281).

- **Pipeline** (`pipeline/`): `ingest.py` downloads the events, `build_db.py` loads them into SQLite, `compute.py`, `momentum.py` and `possession.py` compute the metrics in `data/`.
- **xG**: probability that a shot becomes a goal (StatsBomb model). **xA**: xG of the shots created by a player's passes.
- **PPDA**: opponent passes in their own 60% of the pitch divided by our defensive actions (tackles, interceptions, fouls) in that area.
- **Field tilt**: share of final-third passes played by us.
- **Progressive pass**: completed pass that moves the ball at least 25% closer to goal (corners excluded).
- **Expected threat (xT)**: value of having the ball in each of 12×8 zones, estimated from all events of the 34 matches with Karun Singh's public method. **Momentum**: xT gained by completed open-play passes and carries, per minute, Leverkusen minus opponent, smoothed with a 0.75 decay per minute and reset at half time.
- **Balls won**: successful recoveries, interceptions won, tackles won. **Balls lost**: passes that do not reach a team-mate, failed dribbles, dispossessions, miscontrols.
- **Pass network**: only until the first substitution, so that eleven players are stable.

**Player scouting · Premier League 2020/21** — FBref CSV exports (shooting, defending, progression). The goalkeeper chart uses a separate multi-club sample (Excel-Porteros.csv) whose league and season are not stated.

- **Percentile**: share of positional peers with a lower value (ties count half).
- Minimum playing time: 10 full matches for defenders, 6.5 for forwards and the beeswarm.
""")
