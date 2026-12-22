#!/usr/bin/env python3
"""Gridiron Lab data builder: turns nflverse files into small JSON files the app loads.
Usage: python build_data.py <input_dir> <output_dir> <season>
Each dataset is optional: if a file is missing the app is told it is unavailable."""
import sys, os, json, math, datetime
import pandas as pd
import numpy as np

IN, OUT, SEASON = sys.argv[1], sys.argv[2], int(sys.argv[3])
os.makedirs(OUT, exist_ok=True)
FIX = {'LA': 'LAR', 'WAS': 'WSH', 'JAC': 'JAX', 'STL': 'LAR', 'SD': 'LAC', 'OAK': 'LV'}
fix = lambda t: FIX.get(t, t)
meta = {'updated': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'season': SEASON, 'week': None, 'sources': {}}

def rd(x, d=3):
    if x is None: return None
    try:
        if isinstance(x, (np.floating, float)) and (math.isnan(x) or math.isinf(x)): return None
        return round(float(x), d)
    except Exception: return None
def path(n): return os.path.join(IN, n)
def have(n): return os.path.exists(path(n)) and os.path.getsize(path(n)) > 1000
def dump(name, obj):
    with open(os.path.join(OUT, name), 'w') as f: json.dump(obj, f, separators=(',', ':'))
def mean(s): s = s.dropna(); return rd(s.mean()) if len(s) else None
def rate(s): s = s.dropna(); return rd(s.mean(), 4) if len(s) else None

# ---------------- play-by-play: team efficiency, situational, QBs ----------------
pbp = None
pf = f'play_by_play_{SEASON}.csv.gz'
if have(pf):
    pbp = pd.read_csv(path(pf), low_memory=False)
    pbp = pbp[pbp.season_type == 'REG'] if 'season_type' in pbp else pbp
    meta['week'] = int(pbp.week.max()); meta['sources']['pbp'] = {'ok': True, 'plays': int(len(pbp)), 'games': int(pbp.game_id.nunique())}
    pbp['posteam'] = pbp.posteam.map(fix); pbp['defteam'] = pbp.defteam.map(fix)
else:
    meta['sources']['pbp'] = {'ok': False}

ftn = None
ff = f'ftn_charting_{SEASON}.csv'
if have(ff) and pbp is not None:
    ftn = pd.read_csv(path(ff), low_memory=False)
    ftn = ftn.rename(columns={'nflverse_game_id': 'game_id', 'nflverse_play_id': 'play_id'})
    keep = ['game_id', 'play_id', 'is_no_huddle', 'is_motion', 'is_play_action', 'is_screen_pass', 'is_rpo', 'is_qb_out_of_pocket', 'is_interception_worthy', 'is_throw_away', 'is_catchable_ball', 'is_contested_ball', 'is_drop', 'n_blitzers', 'n_pass_rushers', 'n_defense_box', 'is_qb_fault_sack']
    ftn = ftn[[c for c in keep if c in ftn.columns]]
    for c in ftn.columns:
        if c.startswith('is_'): ftn[c] = ftn[c].map(lambda v: 1.0 if str(v).upper() in ('TRUE', '1', '1.0') else (0.0 if str(v).upper() in ('FALSE', '0', '0.0') else np.nan))
    pbp = pbp.merge(ftn, on=['game_id', 'play_id'], how='left')
    meta['sources']['ftn'] = {'ok': True, 'charted': int(pbp['is_play_action'].notna().sum())}
else:
    meta['sources']['ftn'] = {'ok': False}

teams, league, qbs = {}, {}, []
if pbp is not None:
    P = pbp[((pbp['pass'] == 1) | (pbp['rush'] == 1)) & pbp.epa.notna() & pbp.posteam.notna()].copy()
    P['isPass'] = (P['pass'] == 1).astype(float)
    P['expl'] = np.where(P.isPass == 1, P.yards_gained >= 20, P.yards_gained >= 10).astype(float)
    P['neutral'] = ((P.wp.between(.2, .8)) & (P.half_seconds_remaining > 120)).astype(bool)
    P['pressure'] = ((P.qb_hit == 1) | (P.sack == 1)).astype(float)
    hasF = 'is_play_action' in P.columns
    if hasF: P['blitz'] = np.where(P.n_blitzers.notna(), (P.n_blitzers > 0).astype(float), np.nan)
    def sit(df):
        d, t = df.down, df.ydstogo
        m = {'1st & 10': (d == 1) & (t >= 10), '2nd & short (1-3)': (d == 2) & (t <= 3), '2nd & long (8+)': (d == 2) & (t >= 8), '3rd & short (1-2)': (d == 3) & (t <= 2), '3rd & medium (3-6)': (d == 3) & t.between(3, 6), '3rd & long (7+)': (d == 3) & (t >= 7),
             '4th down': d == 4, 'Red zone': df.yardline_100 <= 20, 'Goal to go': df.goal_to_go == 1, 'Two-minute (end of half)': df.half_seconds_remaining <= 120, 'Trailing': df.score_differential < 0, 'Leading': df.score_differential > 0, 'Tied': df.score_differential == 0}
        return {k: [rd(df[v].success.mean(), 3) if v.sum() else None, int(v.sum()), rd(df[v].isPass.mean(), 3) if v.sum() else None] for k, v in m.items()}
    def side(df):
        pa, ru = df[df.isPass == 1], df[df.isPass == 0]
        o = {'plays': int(len(df)), 'epa': mean(df.epa), 'sr': rate(df.success), 'epaPass': mean(pa.epa), 'epaRush': mean(ru.epa), 'srPass': rate(pa.success), 'srRush': rate(ru.success), 'expl': rate(df.expl),
             'passRate': rate(df.isPass), 'edPass': rate(df[(df.down <= 2) & df.neutral].isPass), 'proe': rd(df.pass_oe.dropna().mean(), 2) if 'pass_oe' in df else None,
             'pressure': rate(pa.pressure), 'sackRate': rate(pa.sack), 'cpoe': mean(pa.cpoe), 'adot': mean(pa.air_yards), 'shotgun': rate(df.shotgun), 'noHuddle': rate(df.no_huddle)}
        if hasF:
            o.update({'pa': rate(pa.is_play_action), 'rpo': rate(df.is_rpo), 'screen': rate(pa.is_screen_pass), 'motion': rate(df.is_motion), 'blitz': rate(pa.blitz), 'rushers': mean(pa.n_pass_rushers), 'box': mean(df.n_defense_box), 'drops': rate(pa[pa.is_catchable_ball == 1].is_drop) if 'is_drop' in pa else None, 'intWorthy': rate(pa.is_interception_worthy)})
        return o
    # drives
    D = pbp[pbp.fixed_drive.notna() & pbp.posteam.notna()].groupby(['game_id', 'posteam', 'fixed_drive']).agg(res=('fixed_drive_result', 'first'), start=('yardline_100', 'first')).reset_index()
    pts = {'Touchdown': 7, 'Field goal': 3, 'Opp touchdown': -7, 'Safety': -2}
    D['pts'] = D.res.map(pts).fillna(0); D['start'] = 100 - D.start
    Dd = D.copy(); Dd['defteam'] = Dd.merge(pbp[['game_id', 'posteam', 'defteam']].drop_duplicates(), on=['game_id', 'posteam'], how='left')['defteam'].values
    for t in sorted(set(P.posteam.dropna())):
        off, de = P[P.posteam == t], P[P.defteam == t]
        dr_o, dr_d = D[D.posteam == t], Dd[Dd.defteam == t]
        wk = [{'w': int(w), 'o': mean(off[off.week == w].epa), 'd': mean(de[de.week == w].epa)} for w in sorted(set(off.week) | set(de.week))]
        teams[t] = {'off': side(off), 'def': side(de), 'ppd': rd(dr_o.pts.mean(), 2), 'ppdA': rd(dr_d.pts.mean(), 2), 'start': rd(dr_o.start.mean(), 1), 'startA': rd(dr_d.start.mean(), 1), 'drives': int(len(dr_o)),
                    'tdDrive': rate((dr_o.res == 'Touchdown').astype(float)), 'toDrive': rate(dr_o.res.isin(['Turnover', 'Opp touchdown']).astype(float)), 'sitO': sit(off), 'sitD': sit(de), 'wk': wk}
    league = {'off': side(P), 'ppd': rd(D.pts.mean(), 2), 'start': rd(D.start.mean(), 1), 'sit': sit(P)}
    # QBs
    Q = pbp[(pbp.qb_dropback == 1) & pbp.passer_player_id.notna()].copy() if 'qb_dropback' in pbp else pbp.iloc[0:0]
    Q['team'] = Q.posteam
    bands = [('Behind LOS', -99, -1), ('0-5', 0, 5), ('6-10', 6, 10), ('11-15', 11, 15), ('16-20', 16, 20), ('21-30', 21, 30), ('31+', 31, 99)]
    ngsP = None
    if have('ngs_passing.csv.gz'):
        g = pd.read_csv(path('ngs_passing.csv.gz')); g = g[(g.season == SEASON) & (g.week == 0)]; ngsP = {r.player_gsis_id: r for r in g.itertuples()}
        meta['sources']['ngs'] = {'ok': True}
    else: meta['sources']['ngs'] = {'ok': False}
    for pid, df in Q.groupby('passer_player_id'):
        if len(df) < 60: continue
        att = df[(df.pass_attempt == 1) & (df.sack != 1)]
        b = []
        for lab, lo, hi in bands:
            x = att[att.air_yards.between(lo, hi)]
            b.append({'b': lab, 'att': int(len(x)), 'cmp': rate(x.complete_pass), 'epa': mean(x.epa), 'int': int(x.interception.sum()), 'td': int(x.pass_touchdown.sum())})
        q = {'id': pid, 'name': df.passer_player_name.dropna().iloc[-1], 'team': df.team.dropna().iloc[-1], 'teams': sorted(set(df.team.dropna())), 'db': int(len(df)), 'epa': mean(df.epa), 'sr': rate(df.success), 'cpoe': mean(df.cpoe), 'adot': mean(att.air_yards),
             'sack': rate(df.sack), 'pressure': rate(df.pressure if 'pressure' in df else ((df.qb_hit == 1) | (df.sack == 1)).astype(float)), 'bands': b, 'games': int(df.game_id.nunique()), 'lastWeek': int(df.week.max())}
        if hasF:
            fz = df.copy(); fz['blitz'] = np.where(fz.n_blitzers.notna(), (fz.n_blitzers > 0).astype(float), np.nan)
            q['vs'] = {k: {'n': int(v.sum()), 'epa': mean(fz[v].epa), 'sr': rate(fz[v].success)} for k, v in {'Blitz': fz.blitz == 1, 'No blitz': fz.blitz == 0, 'Play action': fz.is_play_action == 1, 'No play action': fz.is_play_action == 0, 'Out of pocket': fz.is_qb_out_of_pocket == 1, 'Hit or sacked': (fz.qb_hit == 1) | (fz.sack == 1), 'Not hit or sacked': (fz.qb_hit != 1) & (fz.sack != 1)}.items()}
            q['intWorthy'] = rate(att.is_interception_worthy); q['drops'] = int(att.is_drop.sum()) if 'is_drop' in att else None
        n = ngsP.get(pid) if ngsP else None
        if n is not None: q['ngs'] = {'ttt': rd(n.avg_time_to_throw, 2), 'aggr': rd(n.aggressiveness, 1), 'iay': rd(n.avg_intended_air_yards, 1), 'cpoe': rd(n.completion_percentage_above_expectation, 1), 'xcmp': rd(n.expected_completion_percentage, 1)}
        qbs.append(q)
    qbs.sort(key=lambda q: -q['db'])
    dump('teams.json', {'season': SEASON, 'teams': teams, 'league': league})
    dump('qbs.json', {'season': SEASON, 'qbs': qbs})

# ---------------- weekly player logs, snaps, NGS (one file per team) ----------------
if have(f'stats_player_week_{SEASON}.csv'):
    S = pd.read_csv(path(f'stats_player_week_{SEASON}.csv'), low_memory=False)
    S = S[S.season_type == 'REG'] if 'season_type' in S else S
    S['team'] = S.team.map(fix); S['opponent_team'] = S.opponent_team.map(fix)
    meta['sources']['stats'] = {'ok': True, 'rows': int(len(S))}
    snaps = {}
    if have(f'snap_counts_{SEASON}.csv'):
        sc = pd.read_csv(path(f'snap_counts_{SEASON}.csv')); sc = sc[sc.game_type == 'REG'] if 'game_type' in sc else sc; sc['team'] = sc.team.map(fix)
        for r in sc.itertuples(): snaps[(r.player.lower().replace('.', '').replace(' jr', '').replace(' sr', '').replace(' iii', '').replace(' ii', ''), r.team, int(r.week))] = (rd(r.offense_pct, 2), rd(r.defense_pct, 2))
        meta['sources']['snaps'] = {'ok': True}
    else: meta['sources']['snaps'] = {'ok': False}
    ngsR, ngsU = {}, {}
    if have('ngs_receiving.csv.gz'):
        g = pd.read_csv(path('ngs_receiving.csv.gz')); g = g[(g.season == SEASON) & (g.week == 0)]
        ngsR = {r.player_gsis_id: {'sep': rd(r.avg_separation, 2), 'cush': rd(r.avg_cushion, 2), 'yacoe': rd(r.avg_yac_above_expectation, 2), 'iay': rd(r.avg_intended_air_yards, 1), 'airShare': rd(r.percent_share_of_intended_air_yards, 1)} for r in g.itertuples()}
    if have('ngs_rushing.csv.gz'):
        g = pd.read_csv(path('ngs_rushing.csv.gz')); g = g[(g.season == SEASON) & (g.week == 0)]
        ngsU = {r.player_gsis_id: {'ryoe': rd(r.rush_yards_over_expected_per_att, 2), 'box8': rd(r.percent_attempts_gte_eight_defenders, 1), 'eff': rd(r.efficiency, 2), 'ttl': rd(r.avg_time_to_los, 2)} for r in g.itertuples()}
    norm = lambda n: str(n).lower().replace('.', '').replace(' jr', '').replace(' sr', '').replace(' iii', '').replace(' ii', '')
    F = ['week', 'opponent_team', 'completions', 'attempts', 'passing_yards', 'passing_tds', 'passing_interceptions', 'sacks_suffered', 'carries', 'rushing_yards', 'rushing_tds', 'targets', 'receptions', 'receiving_yards', 'receiving_tds', 'target_share', 'def_tackles_solo', 'def_tackle_assists', 'def_sacks', 'def_interceptions', 'def_pass_defended', 'def_qb_hits', 'fg_made', 'fg_att', 'passing_epa', 'rushing_epa', 'receiving_epa', 'fantasy_points_ppr']
    F = [c for c in F if c in S.columns]
    allp = {}
    for (pid, team), df in S.groupby(['player_id', 'team']):
        df = df.sort_values('week'); r0 = df.iloc[-1]
        rows = []
        for r in df.itertuples():
            row = [getattr(r, c) for c in F]; row = [x if isinstance(x, str) else (rd(x, 3) if isinstance(x, float) and not float(x).is_integer() else (int(x) if x == x and x is not None else None)) for x in row]
            sn = snaps.get((norm(r.player_display_name), team, int(r.week)))
            rows.append(row + [sn[0] if sn else None, sn[1] if sn else None])
        p = {'id': pid, 'name': r0.player_display_name, 'pos': r0.position, 'g': rows}
        if pid in ngsR: p['ngsR'] = ngsR[pid]
        if pid in ngsU: p['ngsU'] = ngsU[pid]
        allp.setdefault(team, []).append(p)
    for t, ps in allp.items(): dump(f'players_{t}.json', {'season': SEASON, 'cols': F + ['offPct', 'defPct'], 'players': ps})
    meta['teamsWithPlayers'] = sorted(allp)
else:
    meta['sources']['stats'] = {'ok': False}

# ---------------- officials: referee crew penalty tendencies (this season + last) ----------------
if have('officials.csv'):
    O = pd.read_csv(path('officials.csv')); O = O[O.position.astype(str).str.lower() == 'referee']
    frames = [pbp] if pbp is not None else []
    pf2 = f'play_by_play_{SEASON - 1}.csv.gz'
    if have(pf2): frames.append(pd.read_csv(path(pf2), low_memory=False, usecols=['game_id', 'season_type', 'penalty', 'penalty_team', 'penalty_yards', 'penalty_type', 'home_team', 'away_team']))
    if frames:
        A = pd.concat([f[['game_id', 'penalty', 'penalty_team', 'penalty_yards', 'penalty_type', 'home_team', 'away_team']] for f in frames])
        A = A[A.penalty == 1]
        games = pd.concat([f[['game_id', 'home_team', 'away_team']].drop_duplicates() for f in frames]).drop_duplicates('game_id')
        G = games.merge(O[['game_id', 'official_name']], on='game_id', how='inner')
        per = A.groupby('game_id').agg(n=('penalty', 'size'), y=('penalty_yards', 'sum')).reset_index()
        A['home'] = (A.penalty_team == A.home_team).astype(int)
        hp = A.groupby('game_id').home.sum().reset_index()
        G = G.merge(per, on='game_id', how='left').merge(hp, on='game_id', how='left').fillna({'n': 0, 'y': 0, 'home': 0})
        types = ['Offensive Holding', 'Defensive Pass Interference', 'Roughing the Passer', 'False Start', 'Defensive Holding', 'Unnecessary Roughness']
        tc = A[A.penalty_type.isin(types)].groupby(['game_id', 'penalty_type']).size().unstack(fill_value=0).reset_index()
        G = G.merge(tc, on='game_id', how='left').fillna(0)
        refs = {}
        for name, df in G.groupby('official_name'):
            refs[name] = {'games': int(len(df)), 'pen': rd(df.n.mean(), 2), 'yds': rd(df.y.mean(), 1), 'homeShare': rd(df.home.sum() / max(1, df.n.sum()), 3), 'types': {t: rd(df[t].mean(), 2) for t in types if t in df}}
        lg = {'pen': rd(G.n.mean(), 2), 'yds': rd(G.y.mean(), 1), 'homeShare': rd(G.home.sum() / max(1, G.n.sum()), 3), 'types': {t: rd(G[t].mean(), 2) for t in types if t in G}, 'sd': rd(G.groupby('official_name').n.mean().std(), 2)}
        dump('refs.json', {'seasons': [SEASON - 1, SEASON], 'league': lg, 'refs': refs})
        meta['sources']['officials'] = {'ok': True, 'refs': len(refs)}
else:
    meta['sources']['officials'] = {'ok': False}

# ---------------- per-game efficiency history for the prediction engine (eff.json) ----------------
# One row per game: [season, week, kickoff (minutes since 1970), home, away, home pts, away pts, neutral, home pass EPA, home rush EPA, away pass EPA, away rush EPA, home QB id, away QB id]
# plus each quarterback's dropbacks and EPA by week. Older seasons already in the file are kept, so quarterback history builds up over time.
def build_eff():
    ep = os.path.join(OUT, 'eff.json')
    E = None
    for f in (ep, 'eff.json'):  # last build, else the starter file at the top of the repository
        try: E = json.load(open(f)); break
        except Exception: pass
    if not E: E = {'v': 1, 't0': int(datetime.datetime(SEASON - 1, 8, 1, tzinfo=datetime.timezone.utc).timestamp() // 60), 'tau': 900, 'games': [], 'q': {}}
    cols = ['game_id', 'season', 'week', 'game_date', 'home_team', 'away_team', 'home_score', 'away_score', 'location', 'posteam', 'play_type', 'epa', 'qb_epa', 'pass_attempt', 'sack', 'two_point_attempt', 'passer_player_id', 'passer_player_name', 'rusher_player_id', 'qb_dropback', 'desc']
    full = {}
    if have(f'stats_player_week_{SEASON}.csv'):
        s = pd.read_csv(path(f'stats_player_week_{SEASON}.csv'), low_memory=False, usecols=['player_id', 'player_display_name']); full = dict(zip(s.player_id, s.player_display_name))
    added = []
    for y in (SEASON - 1, SEASON):
        f = f'play_by_play_{y}.csv.gz'
        if not have(f): continue
        p = pd.read_csv(path(f), low_memory=False, usecols=lambda c: c in cols)
        for c in ('home_team', 'away_team', 'posteam'): p[c] = p[c].map(fix)
        last = p[p['desc'].astype(str).str.contains('END GAME', case=False)].game_id.unique()
        p = p[p.game_id.isin(last)]  # finished games only
        if not len(p): continue
        old = {(g[0], g[1], g[3]): g[2] for g in E['games']}
        rows = []; qn = {}
        for gid, d in p.groupby('game_id'):
            r = d.iloc[0]; h, a = r.home_team, r.away_team
            pa = d[(d.pass_attempt == 1) & (d.two_point_attempt != 1) & d.passer_player_id.notna()]; ru = d[(d.play_type == 'run') & (d.two_point_attempt != 1)]
            eff = lambda t: (round(float(pa[pa.posteam == t].qb_epa.sum()), 1), round(float(ru[ru.posteam == t].epa.sum()), 1))
            qb = {}
            for t in (h, a):
                x = pa[pa.posteam == t]; vc = x.passer_player_id.value_counts(); first = x.passer_player_id.iloc[0] if len(x) else None
                qb[t] = first if first is not None and vc.get(first, 0) >= 5 else (vc.index[0] if len(vc) else None)
                for pid, z in x.groupby('passer_player_id'):
                    k = (pid, int(r.season) * 100 + int(r.week)); e = float(z.qb_epa.sum() + ru[(ru.posteam == t) & (ru.rusher_player_id == pid)].epa.sum()); o = qn.get(k, [0, 0.0]); qn[k] = [o[0] + len(z), o[1] + e]
                    if pid not in E['q']: E['q'][pid] = {'n': full.get(pid, z.passer_player_name.iloc[0]), 'p': [0, 0], 'g': []}
            t0 = int(pd.Timestamp(str(r.game_date) + ' 18:00', tz='UTC').timestamp() // 60)
            rows.append([int(r.season), int(r.week), old.get((int(r.season), int(r.week), h), t0), h, a, int(r.home_score), int(r.away_score), 1 if r.location == 'Neutral' else 0, *eff(h), *eff(a), qb[h], qb[a]])
        E['games'] = [g for g in E['games'] if g[0] != y] + rows
        for q in E['q'].values(): q['g'] = [x for x in q['g'] if x[0] // 100 != y]
        for (pid, k), v in qn.items(): E['q'][pid]['g'].append([k, v[0], round(v[1], 1)])
        added.append(y)
    if not added: meta['sources']['eff'] = {'ok': False}; return
    for pid, q in E['q'].items():
        q['g'].sort()
        if pid in full: q['n'] = full[pid]
    E['games'].sort(key=lambda g: g[2]); dump('eff.json', E)
    meta['sources']['eff'] = {'ok': True, 'games': len(E['games']), 'rebuilt': added}
try: build_eff()
except Exception as ex: meta['sources']['eff'] = {'ok': False, 'note': str(ex)[:120]}

meta['sources']['participation'] = {'ok': False, 'note': 'nflverse has not published coverage participation data for this season'}
dump('meta.json', meta)
print(json.dumps(meta, indent=1))
