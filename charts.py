"""Plotly figures for the Football Analysis app.

All pitch charts use StatsBomb coordinates (120 x 80, team attacking left to right).
"""
import math

import numpy as np
import pandas as pd
import plotly.graph_objects as go

BLUE = '#2a78d6'      # Leverkusen / selected player
ORANGE = '#e0663a'    # opponent / comparison
GREY = '#9aa0a6'
LINE = '#c9ccd1'      # pitch lines and grid
TEXT = '#3c4043'
FONT = dict(family='Inter, system-ui, sans-serif', size=12, color=TEXT)


def _layout(fig, height, **kw):
    fig.update_layout(height=height, margin=kw.pop('margin', dict(l=10, r=10, t=10, b=10)), paper_bgcolor='rgba(0,0,0,0)',
                      plot_bgcolor='rgba(0,0,0,0)', font=FONT, showlegend=kw.pop('showlegend', False),
                      hoverlabel=dict(bgcolor='white', font_size=12), **kw)
    return fig


def _axes(fig, x_title=None, y_title=None):
    fig.update_xaxes(title=x_title, showgrid=False, zeroline=False, linecolor=LINE, ticks='outside', tickcolor=LINE)
    fig.update_yaxes(title=y_title, gridcolor='#eceef0', zeroline=False, linecolor=LINE)
    return fig


# ---------------------------------------------------------------- pitch
def pitch(height=420):
    """Empty horizontal pitch, 120 x 80, y axis pointing down like StatsBomb."""
    fig = go.Figure()
    s = dict(type='rect', line=dict(color=LINE, width=1.5), layer='below')
    for x0, y0, x1, y1 in [(0, 0, 120, 80), (0, 18, 18, 62), (102, 18, 120, 62), (0, 30, 6, 50), (114, 30, 120, 50),
                           (-2, 36, 0, 44), (120, 36, 122, 44)]:
        fig.add_shape(x0=x0, y0=y0, x1=x1, y1=y1, **s)
    fig.add_shape(type='line', x0=60, x1=60, y0=0, y1=80, line=dict(color=LINE, width=1.5), layer='below')
    fig.add_shape(type='circle', x0=50, x1=70, y0=30, y1=50, line=dict(color=LINE, width=1.5), layer='below')
    for cx, sign in [(12, 1), (108, -1)]:
        t = np.linspace(-0.93, 0.93, 30)
        xs = cx + sign * 10 * np.cos(t)
        ys = 40 + 10 * np.sin(t)
        keep = (xs >= 18) if sign == 1 else (xs <= 102)
        fig.add_trace(go.Scatter(x=xs[keep], y=ys[keep], mode='lines', line=dict(color=LINE, width=1.5), hoverinfo='skip', showlegend=False))
    fig.update_xaxes(range=[-3, 123], visible=False, constrain='domain')
    fig.update_yaxes(range=[82, -2], visible=False, scaleanchor='x', scaleratio=1)
    return _layout(fig, height)


def _grid_layer(fig, counts, nx, ny, color, labels=True, hover=None, outline_max=False):
    cw, ch = 120 / nx, 80 / ny
    tot = counts.sum() or 1
    mx = counts.max() or 1
    for j in range(ny):
        for i in range(nx):
            n = counts[j, i]
            a = 0.06 + 0.8 * n / mx
            fig.add_shape(type='rect', x0=i * cw + 0.6, x1=(i + 1) * cw - 0.6, y0=j * ch + 0.6, y1=(j + 1) * ch - 0.6,
                          fillcolor=color, opacity=a, line=dict(color=TEXT if (outline_max and n == mx and n > 0) else 'rgba(0,0,0,0)', width=2),
                          layer='below')
    xs, ys, txt, hv = [], [], [], []
    for j in range(ny):
        for i in range(nx):
            n = counts[j, i]
            xs.append((i + .5) * cw); ys.append((j + .5) * ch)
            txt.append(f'{100 * n / tot:.0f}%' if (labels and n) else '')
            hv.append(hover[j][i] if hover else f'{n} ({100 * n / tot:.0f}%)')
    fig.add_trace(go.Scatter(x=xs, y=ys, mode='text', text=txt, textfont=dict(color=TEXT, size=12),
                             hovertext=hv, hoverinfo='text'))
    return fig


# ---------------------------------------------------------------- season
def xg_trend(m):
    fig = go.Figure()
    hover = [f"MD{r.matchweek} {'vs' if r.venue == 'Home' else '@'} {r.opponent}<br>{r.score} · xG {r.xg_for:.2f} – {r.xg_against:.2f}"
             for r in m.itertuples()]
    fig.add_bar(x=m.matchweek, y=m.xg_for, marker_color=BLUE, name='Leverkusen xG', hovertext=hover, hoverinfo='text')
    fig.add_bar(x=m.matchweek, y=-m.xg_against, marker_color=ORANGE, name='Opponent xG', hovertext=hover, hoverinfo='text')
    g1, g2 = m[m.gf > 0], m[m.ga > 0]
    fig.add_scatter(x=g1.matchweek, y=g1.gf, mode='markers', marker=dict(color=TEXT, size=7, line=dict(color='white', width=1)),
                    name='Goals', hoverinfo='skip')
    fig.add_scatter(x=g2.matchweek, y=-g2.ga, mode='markers', marker=dict(color=TEXT, size=7, line=dict(color='white', width=1)),
                    showlegend=False, hoverinfo='skip')
    fig.update_layout(barmode='relative', bargap=0.25)
    _axes(fig, None, 'xG (above: created, below: conceded)')
    fig.update_xaxes(tickmode='array', tickvals=m.matchweek[::3], ticktext=[f'MD{w}' for w in m.matchweek[::3]], tickangle=0)
    fig.update_yaxes(tickvals=[-4, -2, 0, 2, 4], ticktext=['4', '2', '0', '2', '4'])
    return _layout(fig, 320, showlegend=True, legend=dict(orientation='h', y=-0.15))


def line_trend(m, field, name, ref, ref_label, y_range=None, suffix=''):
    fig = go.Figure()
    fig.add_scatter(x=m.matchweek, y=m[field], mode='lines+markers', line=dict(color=BLUE, width=2),
                    marker=dict(size=6, line=dict(color='white', width=1)),
                    hovertext=[f"MD{r.matchweek} {'vs' if r.venue == 'Home' else '@'} {r.opponent} ({r.score})<br>{name} {getattr(r, field):.1f}{suffix}"
                               for r in m.itertuples()], hoverinfo='text')
    fig.add_hline(y=ref, line=dict(color=GREY, dash='dash', width=1), annotation_text=ref_label, annotation_position='top right')
    _axes(fig, 'Matchday', name)
    if y_range:
        fig.update_yaxes(range=y_range)
    return _layout(fig, 260)


# ---------------------------------------------------------------- match
def compare_table(r):
    """Rows of (label, leverkusen, opponent, format)."""
    return [('xG', r.xg_for, r.xg_against, '{:.2f}'), ('Shots', r.shots_for, r.shots_against, '{:.0f}'),
            ('Shots on target', r.sot_for, r.sot_against, '{:.0f}'), ('Passes', r.passes_for, r.passes_against, '{:.0f}'),
            ('Pass accuracy %', r.pass_pct_for, r.pass_pct_against, '{:.1f}'),
            ('Progressive passes', r.prog_for, r.prog_against, '{:.0f}'),
            ('PPDA (lower = more pressing)', r.ppda_for, r.ppda_against, '{:.1f}')]


def compare(r):
    rows = compare_table(r)[::-1]
    labels = [x[0] for x in rows]
    a = [x[1] / max(x[1], x[2], 1e-9) for x in rows]
    b = [x[2] / max(x[1], x[2], 1e-9) for x in rows]
    fig = go.Figure()
    fig.add_bar(y=labels, x=[-v for v in a], orientation='h', marker_color=BLUE, text=[x[3].format(x[1]) for x in rows],
                textposition='outside', hoverinfo='skip', name='Leverkusen')
    fig.add_bar(y=labels, x=b, orientation='h', marker_color=ORANGE, text=[x[3].format(x[2]) for x in rows],
                textposition='outside', hoverinfo='skip', name=r.opponent)
    fig.update_layout(barmode='relative', bargap=0.55)
    fig.update_xaxes(visible=False, range=[-1.6, 1.6])
    fig.update_traces(cliponaxis=False)
    fig.update_yaxes(showgrid=False, ticks='', tickfont=dict(size=12))
    return _layout(fig, 320, showlegend=True, legend=dict(orientation='h', y=1.02, x=0.5, xanchor='center', yanchor='bottom'),
                   margin=dict(l=10, r=10, t=40, b=10))


def xg_flow(sh, opponent):
    sh = sh.sort_values('minute')
    end = max(93, int(sh.minute.max()) if len(sh) else 90)
    fig = go.Figure()
    for side, color, name in [('For', BLUE, 'Leverkusen'), ('Against', ORANGE, opponent)]:
        s = sh[sh.side == side]
        xs = [0] + list(s.minute) + [end]
        ys = [0] + list(s.xg.cumsum()) + [s.xg.sum()]
        fig.add_scatter(x=xs, y=ys, mode='lines', line=dict(color=color, width=2, shape='hv'), name=name, hoverinfo='skip')
        hv = [f"{m}' {p}<br>{'GOAL' if g else o} · xG {x:.2f}" for m, p, g, o, x in zip(s.minute, s.player, s.is_goal, s.outcome, s.xg)]
        fig.add_scatter(x=s.minute, y=s.xg.cumsum(), mode='markers', hovertext=hv, hoverinfo='text', showlegend=False,
                        marker=dict(size=[11 if g else 6 for g in s.is_goal], color=[color if g else 'white' for g in s.is_goal],
                                    line=dict(color=color, width=1.5)))
    fig.add_vline(x=45, line=dict(color=GREY, dash='dot', width=1))
    _axes(fig, 'Minute', 'Cumulative xG')
    fig.update_xaxes(tickvals=[0, 15, 30, 45, 60, 75, 90])
    return _layout(fig, 300, showlegend=True, legend=dict(orientation='h', y=-0.25))


BINS = ["0-15'", "15-30'", "30-45+'", "45-60'", "60-75'", "75-90+'"]


def _bin_minute(minute):
    return min(2, minute // 15) if minute < 45 else min(5, 3 + (minute - 45) // 15)


def xg_by_block(sh, opponent):
    sh = sh.assign(b=sh.minute.apply(_bin_minute))
    f = [sh[(sh.side == 'For') & (sh.b == i)].xg.sum() for i in range(6)]
    a = [sh[(sh.side == 'Against') & (sh.b == i)].xg.sum() for i in range(6)]
    fig = go.Figure()
    fig.add_bar(x=BINS, y=f, marker_color=BLUE, name='Leverkusen', text=[f'{v:.1f}' if v >= .05 else '' for v in f], textposition='outside')
    fig.add_bar(x=BINS, y=a, marker_color=ORANGE, name=opponent, text=[f'{v:.1f}' if v >= .05 else '' for v in a], textposition='outside')
    fig.update_layout(barmode='group', bargap=0.3)
    _axes(fig, None, 'xG')
    return _layout(fig, 300, showlegend=True, legend=dict(orientation='h', y=-0.2))


def momentum(mo, opponent):
    mo = mo.sort_values('t')
    lab = [f"45+{m - 44}'" if p == 1 and m >= 45 else f"90+{m - 89}'" if p == 2 and m >= 90 else f"{m + 1}'"
           for p, m in zip(mo.period, mo.minute)]
    hv = [f"{l}<br>Momentum {v:+.2f}<br>xT added: Leverkusen {a:.2f} · {opponent} {b:.2f}"
          for l, v, a, b in zip(lab, mo.momentum, mo.xt_for, mo.xt_against)]
    fig = go.Figure()
    fig.add_bar(x=mo.t, y=mo.momentum, marker_color=[BLUE if v >= 0 else ORANGE for v in mo.momentum], hovertext=hv, hoverinfo='text')
    mx = max(mo.momentum.abs().max(), 0.1)
    gf = mo[mo.goal_for > 0]; ga = mo[mo.goal_against > 0]
    fig.add_scatter(x=gf.t, y=[mx * 1.15] * len(gf), mode='markers', marker=dict(size=11, color=BLUE, line=dict(color='white', width=1.5)),
                    hovertext=[f'Leverkusen goal {l}' for l in np.array(lab)[mo.goal_for.values > 0]], hoverinfo='text')
    fig.add_scatter(x=ga.t, y=[-mx * 1.15] * len(ga), mode='markers', marker=dict(size=11, color=ORANGE, line=dict(color='white', width=1.5)),
                    hovertext=[f'{opponent} goal {l}' for l in np.array(lab)[mo.goal_against.values > 0]], hoverinfo='text')
    ht = mo[mo.period == 2].t.min()
    if not math.isnan(ht):
        fig.add_vline(x=ht - 0.5, line=dict(color=GREY, dash='dot', width=1))
    ticks = mo[mo.minute.isin([0, 15, 30, 45, 60, 75]) & ~((mo.period == 1) & (mo.minute == 45))]
    fig.update_xaxes(tickvals=ticks.t, ticktext=[f"{m}'" for m in ticks.minute], showgrid=False, zeroline=False)
    fig.update_yaxes(visible=False, range=[-mx * 1.3, mx * 1.3])
    fig.update_layout(bargap=0.15)
    return _layout(fig, 300)


def initiative(mo):
    mo = mo.assign(b=[min(2, m // 15) if p == 1 else 3 + min(2, (m - 45) // 15) for p, m in zip(mo.period, mo.minute)])
    rows = []
    for i, name in enumerate(BINS):
        s = mo[mo.b == i]
        f, a = s.xt_for.sum(), s.xt_against.sum()
        rows.append((name, f, a, 100 * f / (f + a) if f + a > 0 else None))
    fig = go.Figure()
    share = [r[3] if r[3] is not None else 50 for r in rows]
    fig.add_bar(y=BINS, x=share, orientation='h', marker_color=BLUE, name='Leverkusen',
                text=[f'{r[3]:.0f}%' if r[3] is not None else '—' for r in rows], textposition='inside', insidetextanchor='start',
                hovertext=[f'{r[0]}: Leverkusen xT {r[1]:.2f} · opponent xT {r[2]:.2f}' for r in rows], hoverinfo='text')
    fig.add_bar(y=BINS, x=[100 - s for s in share], orientation='h', marker_color=ORANGE, name='Opponent',
                text=[f'{100 - r[3]:.0f}%' if r[3] is not None else '' for r in rows], textposition='inside', insidetextanchor='end',
                hoverinfo='skip')
    fig.add_vline(x=50, line=dict(color=GREY, width=1, dash='dot'), layer='above',
                  annotation_text='50%', annotation_position='top', annotation_font=dict(size=11, color=GREY))
    fig.update_layout(barmode='stack', bargap=0.35, legend_traceorder='normal')
    fig.update_xaxes(visible=False, range=[0, 100])
    fig.update_yaxes(autorange='reversed', showgrid=False)
    fig.update_traces(textfont=dict(color='white'))
    return _layout(fig, 380, showlegend=True, legend=dict(orientation='h', y=-0.06), margin=dict(l=10, r=10, t=30, b=10)), rows


def xt_grid(g):
    fig = pitch(290)
    counts = np.zeros((8, 12))
    hover = [['' for _ in range(12)] for _ in range(8)]
    mx = g.xt.max()
    for r in g.itertuples():
        counts[r.cy, r.cx] = math.sqrt(r.xt / mx)
        hover[r.cy][r.cx] = f'xT {r.xt:.3f}: about {100 * r.xt:.1f}% chance a possession here ends in a goal<br>{r.moves} passes/carries, {r.shots} shots'
    _grid_layer(fig, counts, 12, 8, BLUE, labels=False, hover=hover)
    big = g[g.xt >= 0.04]
    fig.add_scatter(x=big.x0 + 5, y=big.y0 + 5, mode='text', text=[f'{100 * v:.0f}%' for v in big.xt],
                    textfont=dict(color='white', size=11), hoverinfo='skip')
    return fig


def shot_map(sh):
    fig = pitch()
    sh = sh.sort_values('xg', ascending=False)
    for side, color in [('For', BLUE), ('Against', ORANGE)]:
        s = sh[sh.side == side]
        x = s.x if side == 'For' else 120 - s.x
        y = s.y if side == 'For' else 80 - s.y
        fig.add_scatter(x=x, y=y, mode='markers', hoverinfo='text',
                        hovertext=[f"{m}' {p}<br>{'GOAL' if g else o} · {sit}<br>xG {v:.2f}" for m, p, g, o, sit, v in
                                   zip(s.minute, s.player, s.is_goal, s.outcome, s.situation, s.xg)],
                        marker=dict(size=np.maximum(7, np.sqrt(s.xg) * 40), color=color,
                                    opacity=1, line=dict(color=['white' if g else color for g in s.is_goal], width=1.5),
                                    symbol=['circle' if g else 'circle-open' for g in s.is_goal]))
    return fig


def pass_network(nodes, edges):
    fig = pitch()
    by = nodes.set_index('player')
    mx = edges.passes.max() if len(edges) else 1
    for e in edges.itertuples():
        if e.p1 in by.index and e.p2 in by.index:
            a, b = by.loc[e.p1], by.loc[e.p2]
            fig.add_scatter(x=[a.x, b.x], y=[a.y, b.y], mode='lines', hoverinfo='skip',
                            line=dict(color=BLUE, width=0.6 + 5 * e.passes / mx), opacity=0.25 + 0.6 * e.passes / mx)
    mn = nodes.passes.max() or 1
    fig.add_scatter(x=nodes.x, y=nodes.y, mode='markers+text', text=nodes.short, textposition='top center',
                    textfont=dict(size=11, color=TEXT), hoverinfo='text',
                    hovertext=[f'{p}<br>{n} completed passes · {i} passes made + received' for p, n, i in zip(nodes.player, nodes.passes, nodes.involvements)],
                    marker=dict(size=10 + 16 * np.sqrt(nodes.passes / mn), color=BLUE, line=dict(color='white', width=2)))
    return fig


def zone_grid(df, xcol, ycol, color, outline_max=False, hover_fn=None):
    nx, ny = 6, 4
    cx = np.clip((df[xcol] // 20).astype(int), 0, nx - 1)
    cy = np.clip((df[ycol] // 20).astype(int), 0, ny - 1)
    counts = np.zeros((ny, nx))
    for i, j in zip(cx, cy):
        counts[j, i] += 1
    hover = None
    if hover_fn:
        hover = [[hover_fn(df[(cx == i) & (cy == j)], counts[j, i], counts.sum()) for i in range(nx)] for j in range(ny)]
    fig = pitch()
    return _grid_layer(fig, counts, nx, ny, color, hover=hover, outline_max=outline_max)


def defence(da):
    fig = pitch()
    sym = {'Tackle': 'circle', 'Interception': 'diamond', 'Recovery': 'square', 'Block': 'triangle-up', 'Clearance': 'x', 'Foul': 'star'}
    for k, s in sym.items():
        d = da[da.kind == k]
        if len(d):
            fig.add_scatter(x=d.x, y=d.y, mode='markers', name=f'{k} ({len(d)})', marker=dict(symbol=s, size=9, color=BLUE, opacity=0.8,
                            line=dict(color='white', width=1)), hovertext=[f"{m}' {p} · {k}" for m, p in zip(d.minute, d.player)], hoverinfo='text')
    if len(da):
        fig.add_shape(type='line', x0=da.x.mean(), x1=da.x.mean(), y0=0, y1=80, line=dict(color=ORANGE, width=2, dash='dash'))
    return _layout(fig, 440, showlegend=True, legend=dict(orientation='h', y=-0.02))


def player_area(acts):
    fig = pitch()
    if len(acts) >= 3:
        fig.add_trace(go.Histogram2dContour(x=acts.x, y=acts.y, colorscale=[[0, 'rgba(42,120,214,0)'], [1, 'rgba(42,120,214,0.75)']],
                                            showscale=False, contours=dict(coloring='fill', showlines=False), ncontours=8,
                                            hoverinfo='skip', nbinsx=12, nbinsy=8))
        pts = np.c_[acts.x.values, acts.y.values]
        hull = _hull(pts)
        if hull is not None:
            fig.add_scatter(x=list(hull[:, 0]) + [hull[0, 0]], y=list(hull[:, 1]) + [hull[0, 1]], mode='lines',
                            line=dict(color=ORANGE, width=2, dash='dash'), hoverinfo='skip')
    fig.add_scatter(x=acts.x, y=acts.y, mode='markers', marker=dict(size=5, color=TEXT, opacity=0.6),
                    hovertext=[f"{m}' {k}" for m, k in zip(acts.minute, acts.kind)], hoverinfo='text')
    return fig


def _hull(p):
    p = np.unique(p, axis=0)
    if len(p) < 3:
        return None
    p = p[np.lexsort((p[:, 1], p[:, 0]))]
    cross = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, up = [], []
    for q in p:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], q) <= 0:
            lo.pop()
        lo.append(q)
    for q in p[::-1]:
        while len(up) >= 2 and cross(up[-2], up[-1], q) <= 0:
            up.pop()
        up.append(q)
    return np.array(lo[:-1] + up[:-1])


# ---------------------------------------------------------------- players / scouting
def xgxa(ps):
    fig = go.Figure()
    fig.add_scatter(x=ps.xa_p90, y=ps.xg_p90, mode='markers+text', text=[p.split(' ')[-1] for p in ps.player], textposition='middle right',
                    marker=dict(size=8 + 22 * np.sqrt(ps.minutes / ps.minutes.max()), color=BLUE, opacity=0.8, line=dict(color='white', width=2)),
                    hovertext=[f'{p}<br>{m} minutes · {g} goals<br>xG/90 {a:.2f} · xA/90 {b:.2f}' for p, m, g, a, b in
                               zip(ps.player, ps.minutes, ps.goals, ps.xg_p90, ps.xa_p90)], hoverinfo='text')
    _axes(fig, 'xA per 90 (creating) →', '↑ xG per 90 (finishing)')
    fig.update_xaxes(rangemode='tozero'); fig.update_yaxes(rangemode='tozero')
    return _layout(fig, 420)


def pct_rank(arr, v):
    arr = np.asarray(arr, dtype=float)
    arr = arr[~np.isnan(arr)]
    return round(100 * ((arr < v).sum() + 0.5 * (arr == v).sum()) / len(arr))


def pizza(row, group, metrics):
    vals = []
    for f, lab, inv in metrics:
        s = -1 if inv else 1
        vals.append((lab, row[f], pct_rank(s * group[f], s * row[f])))
    n = len(vals)
    fig = go.Figure()
    ang = [i * 360 / n for i in range(n)]
    fig.add_trace(go.Barpolar(r=[max(2, v[2]) for v in vals], theta=ang, width=[360 / n * 0.92] * n,
                              marker_color=BLUE, marker_line_color='white', marker_line_width=1, opacity=0.85,
                              text=[f'{v[0]}<br>Percentile {v[2]} · per 90 {v[1]:.2f}' for v in vals], hoverinfo='text'))
    fig.update_layout(polar=dict(radialaxis=dict(range=[0, 100], tickvals=[25, 50, 75, 100], showticklabels=False, showline=False, ticks='', gridcolor='#e3e5e8'),
                                 angularaxis=dict(direction='clockwise', rotation=90, tickmode='array', tickvals=ang, ticktext=[v[0] for v in vals], gridcolor='#e3e5e8', tickfont=dict(size=11)),
                                 bgcolor='rgba(0,0,0,0)'))
    return _layout(fig, 440, margin=dict(l=110, r=110, t=30, b=30)), vals


def radar(players, group, metrics, names):
    labels = [m[1] for m in metrics] + [metrics[0][1]]
    fig = go.Figure()
    for p, color, name in zip(players, [BLUE, ORANGE], names):
        r = []
        for f, lab, inv in metrics:
            lo, hi = group[f].min(), group[f].max()
            t = (p[f] - lo) / ((hi - lo) or 1)
            r.append(max(0.03, min(1, 1 - t if inv else t)))
        r.append(r[0])
        fig.add_trace(go.Scatterpolar(r=r, theta=labels, fill='toself', name=name, line=dict(color=color, width=2), opacity=0.75,
                                      text=[f'{lab}: {p[f]:.2f}' for f, lab, _ in metrics] + [''], hoverinfo='text+name'))
    fig.update_layout(polar=dict(radialaxis=dict(range=[0, 1], showticklabels=False, showline=False, ticks='', gridcolor='#e3e5e8'),
                                 angularaxis=dict(gridcolor='#e3e5e8', tickfont=dict(size=11)), bgcolor='rgba(0,0,0,0)'))
    return _layout(fig, 440, showlegend=True, legend=dict(orientation='h', y=-0.1), margin=dict(l=100, r=100, t=30, b=40))


def beeswarm(df, field, selected, x_title):
    # deterministic vertical jitter: stack points that fall in the same narrow x bin
    d = df.sort_values(field).copy()
    w = (d[field].max() - d[field].min()) / 70 or 1
    bins = (d[field] // w).astype(int)
    off = bins.groupby(bins).cumcount()
    d['yy'] = np.where(off % 2 == 0, off // 2, -(off // 2 + 1))
    sel = d.player == selected
    fig = go.Figure()
    fig.add_scatter(x=d[~sel][field], y=d[~sel].yy, mode='markers', marker=dict(size=6, color=GREY, opacity=0.6),
                    hovertext=[f'{p} ({s}, {pos})<br>{v:.2f}' for p, s, pos, v in zip(d[~sel].player, d[~sel].squad, d[~sel].pos, d[~sel][field])],
                    hoverinfo='text')
    fig.add_scatter(x=d[sel][field], y=d[sel].yy, mode='markers+text', text=[selected], textposition='top center',
                    marker=dict(size=13, color=ORANGE, line=dict(color='white', width=2)), hoverinfo='skip')
    fig.add_vline(x=d[field].mean(), line=dict(color=GREY, dash='dash', width=1), annotation_text=f'avg {d[field].mean():.2f}')
    _axes(fig, x_title, None)
    fig.update_yaxes(visible=False)
    return _layout(fig, 300)


def gk_scatter(g):
    fig = go.Figure()
    fig.add_scatter(x=g.passes_p90, y=g.long_p90, mode='markers', marker=dict(size=9, color=BLUE, opacity=0.75, line=dict(color='white', width=1)),
                    hovertext=[f'{p}<br>{a:.1f} passes/90 · {b:.1f} long/90<br>Goals prevented/90 {c:+.2f}' for p, a, b, c in
                               zip(g.player, g.passes_p90, g.long_p90, g.prevented_p90)], hoverinfo='text')
    ext = pd.concat([g.nlargest(3, 'long_p90'), g.nlargest(3, 'passes_p90'), g.nsmallest(2, 'long_p90')]).drop_duplicates('player')
    fig.add_scatter(x=ext.passes_p90, y=ext.long_p90, mode='text', text=ext.player, textposition='middle right', hoverinfo='skip')
    fig.add_vline(x=g.passes_p90.mean(), line=dict(color=GREY, dash='dash', width=1))
    fig.add_hline(y=g.long_p90.mean(), line=dict(color=GREY, dash='dash', width=1))
    _axes(fig, 'Passes per 90 →', '↑ Long passes per 90')
    return _layout(fig, 420)
