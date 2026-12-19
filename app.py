"""Football Analysis: Bayer Leverkusen 2023/24 from event data and 360 freeze frames (StatsBomb Open Data).

Data in ./data is produced by the scripts in ./pipeline.
Run:  streamlit run app.py
"""
import importlib
import math
from pathlib import Path

import pandas as pd
import streamlit as st

import charts as C

# Streamlit Cloud can pull new code without restarting: app.py runs fresh, but an imported module stays as it was.
# Reloading charts on every run keeps the two in step after a deploy (it takes milliseconds).
C = importlib.reload(C)

st.set_page_config(page_title='Football Analysis · Bayer Leverkusen 2023/24', page_icon='⚽', layout='wide', initial_sidebar_state='auto')
DATA = Path(__file__).parent / 'data'
CFG = {'displayModeBar': False}

st.markdown("""
<style>
.block-container {max-width: 1200px; padding-top: 2rem;}
h1 {font-weight: 500; letter-spacing: -0.01em;}
.sub {color: #6b7178; font-size: 0.88rem; margin-top: -0.6rem; margin-bottom: 0.4rem;}
.lead {color: #5f6368; font-size: 1.05rem;}
[data-testid="stMetricValue"] {font-size: 1.7rem;}
.find-n {font-size: 2.1rem !important; font-weight: 600; color: #2a78d6; line-height: 1.1 !important; margin: 0.1rem 0 0.4rem 0 !important;}
.find-t {font-weight: 600; margin-bottom: 0.25rem;}
.find-s {color: #5f6368; font-size: 0.9rem !important; margin: 0 !important;}
.about {max-width: 680px; font-size: 1.05rem; line-height: 1.6;}
@media (max-width: 640px) {
  h1 {font-size: 1.7rem !important; line-height: 1.2 !important;}
  .block-container {padding-left: 0.8rem; padding-right: 0.8rem; padding-top: 1rem;}
  [data-testid="stMetricValue"] {font-size: 1.4rem;}
  .find-n {font-size: 1.7rem !important;}
}
</style>
""", unsafe_allow_html=True)


@st.cache_data
def load(signature):
    """Read every CSV in data/. `signature` (file names and sizes) is part of the cache key, so a deploy with new
    or changed data files never reuses the tables cached by the previous version."""
    return {name: pd.read_csv(DATA / f'{name}.csv') for name, _ in signature}


D = load(tuple(sorted((f.stem, f.stat().st_size) for f in DATA.glob('*.csv'))))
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


def ratio(num, den):
    return num.sum() / max(1, den.sum())


def finding(number, title, text):
    with st.container(border=True, height='stretch'):
        st.markdown(f'<p class="find-n">{number}</p><p class="find-t">{title}</p><p class="find-s">{text}</p>', unsafe_allow_html=True)


def box():
    """Bordered card; cards side by side in a row get the same height."""
    return st.container(border=True, height='stretch')


# ------------------------------------------------------------------ sidebar menu
with st.sidebar:
    st.markdown('### Football Analysis')
    st.caption('Event data, 360 frames and metrics, built in Python.')
    area = st.radio('Page', ['Bayer Leverkusen 2023/24', 'About me'], label_visibility='collapsed')
    st.divider()
    st.caption('Data: StatsBomb Open Data, 1. Bundesliga 2023/24, events and 360 freeze frames.')
    st.caption('[Code on GitHub](https://github.com/DiegoNandez98/football-analysis)')

# ================================================================== TEAM
if area.startswith('Bayer'):
    rec = f"{(M.result == 'W').sum()}W {(M.result == 'D').sum()}D {(M.result == 'L').sum()}L"
    st.title('Bayer Leverkusen · Bundesliga 2023/24')
    st.markdown(f'<p class="lead">Unbeaten champions: <b>{rec}</b>, <b>{M.points.sum()}</b> points, '
                f'<b>{r1(M.xg_for.sum())}</b> xG created against <b>{r1(M.xg_against.sum())}</b> conceded across 34 league matches.</p>',
                unsafe_allow_html=True)
    t_season, t_match, t_press, t_players, t_lines = st.tabs(['Season', 'Match by match', 'Pressing', 'Players', 'Breaking lines (360)'])
    GS = D['gamestate'].groupby('state', as_index=False)[['minutes', 'npxg_for', 'npxg_against']].sum()
    LG = D['late_goals']
    ppda_season = ratio(M.ppda_passes_for, M.ppda_def_for)

    # -------------------------------------------------------------- season
    with t_season:
        st.markdown('#### The season in three findings')
        gs = GS.set_index('state')
        changed = LG[LG.points_final != LG.points_at_85]
        late_pts = int((LG.points_final - LG.points_at_85).sum())
        trail = gs.loc['Losing', 'minutes']
        lead90 = 90 * gs.loc['Winning', 'npxg_for'] / gs.loc['Winning', 'minutes']
        level90 = 90 * gs.loc['Drawing', 'npxg_for'] / gs.loc['Drawing', 'minutes']
        f = st.columns(3)
        with f[0]:
            finding(f'+{late_pts} points', 'Won from the 85th minute on',
                    f'{LG.late_for.sum()} goals scored and {LG.late_against.sum()} conceded from 85:00 on. '
                    f'They changed the result of {len(changed)} matches.')
        with f[1]:
            finding(f'{trail:.0f} minutes', 'Time spent losing, whole season',
                    f'{100 * trail / gs.minutes.sum():.0f}% of the playing time. Leverkusen were winning for '
                    f'{100 * gs.loc["Winning", "minutes"] / gs.minutes.sum():.0f}% and drawing for '
                    f'{100 * gs.loc["Drawing", "minutes"] / gs.minutes.sum():.0f}%.')
        with f[2]:
            finding(f'{lead90:.2f} npxG/90', 'Chance creation while winning',
                    f'Non-penalty xG per 90 minutes while winning, against {level90:.2f} while drawing. '
                    'The chances created did not drop after taking the lead.')

        k = st.columns(5)
        k[0].metric('Points', f'{M.points.sum()}', help='34 matchdays')
        k[1].metric('Goals for / against', f'{M.gf.sum()} / {M.ga.sum()}')
        k[2].metric('xG for / against', f'{r1(M.xg_for.sum())} / {r1(M.xg_against.sum())}',
                    help=f'Expected goals, StatsBomb model, penalties included. Without penalties: '
                         f'{r1(M.npxg_for.sum())} / {r1(M.npxg_against.sum())}')
        k[3].metric('Pressing (PPDA)', f'{r1(ppda_season)}',
                    help='Season value: all opponent passes in their own 60% divided by all Leverkusen defensive actions there. '
                         'Lower = more intense pressing. Event definitions differ between data providers, so compare it only '
                         'with values computed the same way.')
        k[4].metric('Field tilt', f'{r1(M.field_tilt.mean())}%', help='Average per match of the Leverkusen share of final-third passes')

        with box():
            card('Game state: chances while winning, drawing and losing',
                 'Non-penalty xG per 90 minutes created and conceded in each score situation. Below each label: minutes and share of the season.')
            show(C.gamestate(GS))

        with box():
            card('Chances created vs conceded, every matchday', 'Bars above zero: Leverkusen xG. Below: opponent xG. Dots: actual goals.')
            show(C.xg_trend(M))
        c1, c2 = st.columns(2)
        with c1, box():
            card('Pressing intensity (PPDA)', 'Opponent passes allowed per defensive action. Lower = more pressing. Dashed line: season value.')
            show(C.line_trend(M, 'ppda_for', 'PPDA', ppda_season, f'season {r1(ppda_season)}'))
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

        p1_len = (mo[mo.period == 1].minute.max() + 1) if (mo.period == 1).any() else 45

        with box():
            card('Match overview')
            st.markdown(f"<h3 style='text-align:center;margin:0'>Leverkusen {r.gf} – {r.ga} {r.opponent}</h3>"
                        f"<p class='sub' style='text-align:center;margin-top:4px'>Matchday {r.matchweek} · {r.date} · {r.venue} · "
                        f"Leverkusen field tilt {r.field_tilt:.1f}%</p>", unsafe_allow_html=True)
            show(C.compare(r))
            st.caption('For pressing, the longer bar is the team that pressed more (lower PPDA).')

        st.subheader('Chances')
        c1, c2 = st.columns(2)
        with c1, box():
            card('xG flow', 'Cumulative xG through the match. Each step is a shot; filled circles are goals. Stoppage time included.')
            show(C.xg_flow(sh, r.opponent, p1_len))
        with c2, box():
            card('xG by 15-minute block', "xG produced by each team in every block. Stoppage time stays in its half (30-45+' and 75-90+').")
            show(C.xg_by_block(sh, r.opponent))
        c1, c2 = st.columns(2)
        with c1, box():
            card('Shot map', 'Leverkusen attack right, the opponent left. Size = xG, filled = goal.')
            show(C.shot_map(sh))
        with c2, box():
            card('Initiative every 15 minutes', 'Share of the total threat (xT) created by each team in each block. Above 50%: Leverkusen created more.')
            fig, rows = C.initiative(mo)
            show(fig)
            ok = [x for x in rows if x[3] is not None]
            if ok:
                best, worst = max(ok, key=lambda x: x[3]), min(ok, key=lambda x: x[3])
                st.caption(f'Highest Leverkusen share: {best[0]} ({best[3]:.0f}%). Lowest: {worst[0]} ({worst[3]:.0f}%).')

        st.subheader('Flow of the match')
        with box():
            card('Match momentum, minute by minute',
                 'Threat created by moving the ball into more dangerous zones (expected threat, xT), smoothed minute by minute. '
                 'Blue bars: Leverkusen created more threat. Orange: the opponent did. Dots mark goals; dotted line is half time.')
            show(C.momentum(mo, r.opponent))
            with st.expander('What is xT (expected threat)?'):
                st.markdown('xT is the value of having the ball in a zone: the chance that a possession there ends in a goal, '
                            'estimated on 149 matches (these 34 plus Euro 2024 and the 2022 World Cup). A completed pass or carry from a '
                            'pale zone to a dark one "adds" xT, even if no shot follows. Hover a zone for its value.')
                show(C.xt_grid(D['xt_grid']))

        st.subheader('Territory and structure')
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
            card('Pass network', 'Average positions and links with 3+ completed passes, until the first substitution.')
            show(C.pass_network(D['net_nodes'][D['net_nodes'].match_id == mid], D['net_edges'][D['net_edges'].match_id == mid]))
        with c2, box():
            card('Where passes start and land', 'Share of Leverkusen completed passes per zone.')
            zm = st.segmented_control('Zones', ['Start', 'End', 'Progressive only'], default='Start', key='zones') or 'Start'
            ps = acts[(acts.kind == 'Pass') & (acts.ok == 1)]
            if zm == 'Progressive only':
                ps = ps[ps.prog == 1]
            show(C.zone_grid(ps, 'ex' if zm == 'End' else 'x', 'ey' if zm == 'End' else 'y', C.BLUE))
            st.caption(f'{len(ps)} passes · attacking →')
        c1, c2 = st.columns(2)
        with c1, box():
            da = acts[~acts.kind.isin(['Pass', 'Pressure'])]
            h = da.x.mean() * 105 / 120 if len(da) else float('nan')
            card('Defensive block', f'Tackles, interceptions, recoveries, blocks, clearances and fouls. Dashed line: average height, '
                                    f'about {h:.0f} m from own goal (on a 105 m pitch).')
            show(C.defence(da))
        with c2, box():
            card('Player action area', "Heat map of a player's passes, defensive actions and pressures, with the area that contains them.")
            order = acts.player.value_counts().index.tolist()
            pl = st.selectbox('Player', order)
            pa = acts[acts.player == pl]
            show(C.player_area(pa))
            np_ = (pa.kind == 'Pass').sum()
            st.caption(f'{np_} passes · {len(pa) - np_} defensive actions/pressures · attacking →')

    # -------------------------------------------------------------- pressing
    with t_press:
        st.markdown('<p class="lead">How Leverkusen defend high up and react to losing the ball: how fast they win it back, '
                    'where they press, and what their ball wins lead to. Every number is compared with the opponents in the '
                    'same matches.</p>', unsafe_allow_html=True)
        popts = {'Whole season': None} | {f"MD{r.matchweek} · {r.opponent} ({r.score})": r.match_id for r in M.itertuples()}
        pscope = st.selectbox('Matches', list(popts), key='press_scope')
        pmid = popts[pscope]
        sel = (lambda d: d) if pmid is None else (lambda d: d[d.match_id == pmid])
        PL, PR, PP = sel(D['pressing_losses']), sel(D['pressing_regains']), sel(D['pressures'])
        nmat = 34 if pmid is None else 1
        olab = 'Opponents' if pmid is None else M[M.match_id == pmid].opponent.iloc[0]
        rs = pd.to_numeric(PL.regain_s, errors='coerce')
        lf, la = PL.side == 'For', PL.side == 'Against'
        w5 = lambda m: 100 * (rs[m] <= 5).sum() / max(1, m.sum())
        hi_for = PR[(PR.side == 'For') & (PR.x >= 60)]
        k = st.columns(4)
        k[0].metric('Won back within 5 s', f'{w5(lf):.0f}%', help=f'Share of in-play ball losses. {olab}: {w5(la):.0f}%')
        k[1].metric('Median time to win it back', f'{rs[lf].median():.0f} s', help=f'{olab}: {rs[la].median():.0f} s')
        k[2].metric('Shots conceded after a loss', f'{PL[lf].opp_shots_15.sum() / nmat:.1f}' + (' per match' if nmat > 1 else ''),
                    help=f'Opponent shots within 15 s of a Leverkusen loss, before Leverkusen won the ball back. '
                         f'xG {PL[lf].opp_xg_15.sum():.1f}, goals {int(PL[lf].opp_goals_15.sum())}.')
        k[3].metric('Ball wins in the opponent half', f'{len(hi_for) / nmat:.1f}' + (' per match' if nmat > 1 else ''),
                    help=f'{olab}: {len(PR[(PR.side == "Against") & (PR.x >= 60)]) / nmat:.1f}')

        c1, c2 = st.columns(2)
        with c1, box():
            card('Counter-press: how fast the ball comes back', 'Share of in-play ball losses won back within a given number of seconds.')
            show(C.regain_curve(PL, olab))
        with c2, box():
            card('Won back within 5 seconds, by zone', 'Share of losses won back within 5 seconds, by the third where the ball was lost.')
            show(C.regain_by_third(PL, olab))
        c1, c2 = st.columns(2)
        with c1, box():
            card('Where Leverkusen press', 'Share of Leverkusen pressures per zone. Counter-pressures: within 5 seconds of losing the ball '
                 '(StatsBomb flag). Leverkusen attack left to right.')
            pk = st.segmented_control('Pressures', ['All', 'Counter-press only'], default='All', key='press_kind') or 'All'
            pp = PP if pk == 'All' else PP[PP.counterpress == 1]
            show(C.zone_grid(pp, 'x', 'y', C.BLUE, outline_max=True))
            if len(pp):
                st.caption(f'{len(pp)} pressures · {100 * (pp.x >= 60).mean():.0f}% in the opponent half · '
                           f'ball won back within 5 s after {100 * pp.regain_5.mean():.0f}% of them')
        with c2, box():
            card('What high ball wins lead to', 'Leverkusen ball wins in open play in the opponent half. Orange: Leverkusen '
                 'shot within 15 seconds.')
            show(C.wins_map(PR[PR.side == 'For']))
            st.caption(f'{len(hi_for)} wins in the opponent half · {int((hi_for.shots_15 > 0).sum())} followed by a shot · '
                       f'xG {hi_for.xg_15.sum():.2f} · goals {int(hi_for.goals_15.sum())}')
        if pmid is None:
            with box():
                card('Counter-press match by match', 'Share of Leverkusen in-play losses won back within 5 seconds. Dashed line: season value.')
                pm = D['pressing_losses'].assign(r=lambda d: pd.to_numeric(d.regain_s, errors='coerce'))
                pm = pm[pm.side == 'For'].groupby('match_id').r.apply(lambda r: 100 * (r <= 5).mean()).rename('w5').reset_index()
                mm2 = M.merge(pm, on='match_id')
                show(C.line_trend(mm2, 'w5', 'Won back within 5 s', w5(lf), f'season {w5(lf):.0f}%', [0, 60], '%'))
        with box():
            card('Who leads the press', 'Outfield players with 900+ minutes, whole season.')
            PPl = D['pressing_players']
            PPl = PPl[(PPl.minutes >= 900) & (PPl.position != 'Goalkeeper')]
            pm_ = st.segmented_control('Measure', ['Pressures', 'Counter-pressures', 'Ball wins in opp. half'], default='Pressures',
                                       key='press_players') or 'Pressures'
            f_ = {'Pressures': 'pressures_p90', 'Counter-pressures': 'counterpress_p90', 'Ball wins in opp. half': 'wins_opp_half_p90'}[pm_]
            show(C.rank(PPl, f_, '{:.1f}', lambda r: f'{r.player}<br>{r.minutes} minutes · {r.pressures_p90:.1f} pressures/90 '
                        f'({r.opp_half_pct:.0f}% in opp. half) · {r.counterpress_p90:.1f} counter-pressures/90 · '
                        f'{r.wins_opp_half_p90:.2f} ball wins in opp. half/90'))
            st.caption('Per 90 minutes. Front players press most; centre-backs and midfielders win more balls, so the two '
                       'measures describe different jobs.')
        with st.expander('Definitions and limits'):
            st.markdown("""
- **In-play loss**: incomplete open-play pass, failed dribble, dispossessed or miscontrol. Passes out of play or offside are left out: the opponent gets a restart, so there is nothing to counter-press.
- **Won back**: Leverkusen's next action that shows they have the ball again (pass, carry, shot, completed dribble, successful recovery, interception or tackle won), timed with StatsBomb timestamps. It can come from a restart, for example a free kick after an opponent foul.
- **Ball win**: a possession that starts in open play right after an opponent possession (StatsBomb possessions).
- **Counter-pressure**: StatsBomb's flag for pressure applied within 5 seconds of losing the ball.
- **Opponents**: the teams Leverkusen played, measured in the same matches. Their numbers describe how they played against Leverkusen, not their whole season.
""")

    # -------------------------------------------------------------- players
    with t_players:
        P = D['players']
        with box():
            card('Who creates and who finishes', 'Non-penalty xG and xA per 90 minutes, outfield players with 900+ minutes. '
                 'Circle size = minutes played. Penalties are left out because the taker is a choice, not a skill measure.')
            show(C.xgxa(P[(P.minutes >= 900) & (P.position != 'Goalkeeper')]))
        with box():
            card('Squad season numbers', 'Per-90 values are less reliable for players with few minutes.')
            st.dataframe(P[['player', 'position', 'apps', 'minutes', 'goals', 'pen_goals', 'npxg', 'xa', 'npxg_p90', 'xa_p90', 'prog_passes_p90',
                            'prog_carries_p90', 'def_actions_p90', 'pressures_p90', 'pass_pct']].rename(columns={
                'player': 'Player', 'position': 'Main position', 'apps': 'Apps', 'minutes': 'Minutes', 'goals': 'Goals',
                'pen_goals': 'of which penalties', 'npxg': 'npxG', 'xa': 'xA', 'npxg_p90': 'npxG/90', 'xa_p90': 'xA/90',
                'prog_passes_p90': 'Prog. passes/90', 'prog_carries_p90': 'Prog. carries/90',
                'def_actions_p90': 'Def. actions/90', 'pressures_p90': 'Pressures/90', 'pass_pct': 'Pass %'}),
                hide_index=True, width='stretch')

    # -------------------------------------------------------------- breaking lines (360)
    with t_lines:
        LP, LT, LF = D['lines_players'], D['lines_teams'], D['lines_frames']
        cov = 100 * LP.passes_reliable.sum() / max(1, LP.passes_framed.sum())
        st.markdown('<p class="lead">How many opponents does a pass take out of the game? For every completed open-play pass, '
                    'StatsBomb 360 data shows where the players in the camera view stood when the ball was played. '
                    'An opponent counts as <b>bypassed</b> if they stood between the ball and the goal when the pass was played and behind '
                    'the ball where it was received.</p>', unsafe_allow_html=True)
        with st.expander('How reliable is this? Limits of the metric'):
            st.markdown(f"""
- **Camera view.** 360 frames contain only the players the broadcast camera sees. A pass counts only if the camera saw at
  least 80% of the pitch strip it crosses: {cov:.0f}% of Leverkusen's framed passes qualify. Per-90 values are scaled to
  the minutes covered by those passes.
- **One instant.** The frame is the moment the pass is played; opponents move while the ball travels.
- **Width.** A long diagonal can bypass an opponent far from the ball. Commercial "packing" models share this limit.
- **Coverage.** Frames could be matched to events in {len(LT)} of the 34 matches.
- **Sanity check.** Across outfield players with 900+ minutes, opponents bypassed per 90 correlates with progressive passes
  per 90 (r = {LP.merge(D['players'], on='player').query('minutes_x >= 900 and position != "Goalkeeper"')[['bypassed_p90', 'prog_passes_p90']].corr().iloc[0, 1]:.2f}): related, but not the same thing.
""")
        gk = set(D['players'].query('position == "Goalkeeper"').player)
        el = LP[(LP.minutes >= 900) & ~LP.player.isin(gk)].copy()
        el['up_bypassed_per_pass'] = el.up_bypassed_per_pass.fillna(0)
        c1, c2 = st.columns(2)
        with c1, box():
            card('Who breaks lines', 'Outfield players with 900+ minutes. Pick the measure.')
            mode = st.segmented_control('Measure', ['Per 90', 'Per pass', 'Under pressure'], default='Per 90', key='lines_mode') or 'Per 90'
            field, fmt = {'Per 90': ('bypassed_p90', '{:.0f}'), 'Per pass': ('bypassed_per_pass', '{:.2f}'),
                          'Under pressure': ('up_bypassed_per_pass', '{:.2f}')}[mode]
            names = el.sort_values('bypassed_p90', ascending=False).player.tolist()
            sel = st.session_state.get('lines_player', names[0])
            show(C.lines_rank(el, field, fmt, sel))
            st.caption({'Per 90': 'Opponents bypassed per 90 minutes. Volume: centre-backs and the deep midfielder play the most passes.',
                        'Per pass': 'Opponents bypassed per completed pass: how ambitious each pass is, whatever the volume.',
                        'Under pressure': 'Opponents bypassed per completed pass played under pressure. Small samples for some players.'}[mode])
        with c2, box():
            card('See the pass', 'The passes that bypassed the most opponents. Grey: camera view. Filled orange: opponents bypassed.')
            x1, x2 = st.columns([3, 2])
            pick = x1.selectbox('Player', names, key='lines_player')
            fr = LF[LF.player == pick]
            ranks = sorted(fr['rank'].unique())
            mm = M.set_index('match_id')

            def lab(k):
                row = fr[fr['rank'] == k].iloc[0]
                return f"#{k} · MD{mm.loc[row.match_id, 'matchweek']} {C.clock(row.period, row.minute)}"
            k = x2.selectbox('Pass', ranks, format_func=lab, key='lines_rank')
            one = fr[fr['rank'] == k]
            p = one.iloc[0]
            show(C.lines_frame(one, p))
            st.caption(f"{pick} · MD{mm.loc[p.match_id, 'matchweek']} vs {mm.loc[p.match_id, 'opponent']} · {C.clock(p.period, p.minute)} · "
                       f"{int(p.n_bypassed)} opponents bypassed{' · under pressure' if p.under_pressure else ''} · attacking →")
        with box():
            per_f, per_a = ratio(LT.bypassed_for, LT.passes_for), ratio(LT.bypassed_against, LT.passes_against)
            card('Leverkusen vs opponents, match by match',
                 f'Opponents bypassed by completed passes with a reliable view. Per match: Leverkusen {LT.bypassed_for.mean():.0f}, '
                 f'opponents {LT.bypassed_against.mean():.0f}. Per pass: {per_f:.2f} vs {per_a:.2f}. '
                 'The gap comes from how many passes Leverkusen completed, not from more ambitious single passes. '
                 'Gaps: matches whose frames could not be matched to the events.')
            show(C.lines_teams(LT, M))

# ================================================================== ABOUT
else:
    st.title('About me')
    st.markdown("""
<div class="about">
<p style="font-size:1.25rem;margin-bottom:0"><b>Diego Fernandez</b></p>
<p style="color:#5f6368;margin-top:0">MSc Mathematics · Football Analytics</p>
<p>Football has been a passion of mine for as long as I can remember. Over the years, my interest in mathematics,
statistics and predictive modelling has shaped the way I look at the game.</p>
<p>I hold a Master's degree in Mathematics from the University of Zurich, with a professional background in finance,
data analysis and data engineering.</p>
<p>My interest lies in understanding football beyond the scoreline: how teams create advantages, control games, adapt to
different situations and generate scoring opportunities.</p>
<p>I aim to combine quantitative methods with tactical understanding, turning complex data into insights that are
meaningful to coaches, analysts and decision-makers.</p>
<h4>About this project</h4>
<p>This project explores Bayer Leverkusen's 2023/24 season through event data, statistical modelling and tactical analysis.</p>
<p>The entire analytical pipeline, from raw data processing to modelling and interactive visualisation, was developed
independently using Python and SQL.</p>
<p>The objective is not simply to describe what happened on the pitch, but to investigate the patterns and mechanisms
behind team and individual performances, while being transparent about the limitations of the available data.</p>
</div>
""", unsafe_allow_html=True)
    st.markdown('[LinkedIn](https://www.linkedin.com/in/diego-fv) · [GitHub](https://github.com/DiegoNandez98/football-analysis)')

# ------------------------------------------------------------------ method
with st.expander('Method, definitions and sources'):
    st.markdown("""
**Data** — [StatsBomb Open Data](https://github.com/statsbomb/open-data), 1. Bundesliga 2023/24 (competition 9, season 281):
events, line-ups and 360 freeze frames of all 34 Bayer Leverkusen matches. Coordinates are StatsBomb's 120 × 80 yards.

- **Pipeline** (`pipeline/`): `ingest.py` downloads the data, `build_db.py` loads it into SQLite, `compute.py`, `momentum.py`,
  `possession.py`, `pressing.py` and `lines.py` compute the tables in `data/`. Check: the computed season (90 points, 89 goals scored, 24 conceded) matches the real one.
- **xG**: probability that a shot becomes a goal (StatsBomb model). **npxG**: xG without penalties. **xA**: xG of the shots created by a player's passes.
- **Game state**: the score from Leverkusen's side just before each moment: winning, drawing or losing.
- **PPDA**: opponent passes in their own 60% of the pitch divided by Leverkusen defensive actions (tackles, interceptions, fouls)
  in that area. The season value is the ratio of the season totals, not the average of the 34 match values.
- **Field tilt**: share of final-third passes played by Leverkusen.
- **Progressive pass or carry**: completed pass or carry that moves the ball forward and at least 25% closer to the centre of
  the opponent goal (corners excluded). Same rule for passes and carries.
- **Expected threat (xT)**: value of having the ball in each of 12×8 zones, Karun Singh's public method, trained on 149 matches
  (these 34, Euro 2024, World Cup 2022) so that it does not describe one team's style only. **Momentum**: xT added by completed
  open-play passes and carries, per minute, Leverkusen minus opponent, smoothed with a 0.75 decay per minute (a display choice)
  and reset at half time.
- **Pressing and counter-press**: see the definitions in the Pressing tab.
- **Opponents bypassed (360)**: see the limits in the Breaking lines tab.
- **Balls won**: successful recoveries, interceptions won, tackles won. **Balls lost**: passes that do not reach a team-mate,
  failed dribbles, dispossessions, miscontrols.
- **Pass network**: only until the first substitution, so that eleven players are stable.

PPDA, field tilt, progressive actions, xT and opponents bypassed follow public definitions, not any provider's proprietary ones.
""")
