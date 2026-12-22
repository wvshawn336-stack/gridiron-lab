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


# ================= COLLEGE MODEL (cfbfastR play data, refreshed daily) =================
# Opponent-adjusted ratings from points, passing, rushing and success rate, with a preseason prior built from the last two seasons, conference
# strength and how much of last year's production returned. Settings were chosen on 2016-2020 and tested on 2021-2026.
CFB_RAW = 'https://raw.githubusercontent.com/sportsdataverse/cfbfastR-data/main/'
CFB_K = json.loads('''{"C": {"m": {"c0": 2.18914, "hfa": 0.96254, "pts": [0.55936, 0.59977], "ep": [1.21575, 2.66264], "er": [4.57731, 14.43684], "sr": [46.95609, 22.20345], "qb": 10.36506, "yr": -0.82722}, "t": {"c0": -0.16665, "pts": 0.43014, "ep": 1.90799, "er": 5.325, "sr": 6.07504, "plays": 0.22159}}, "ep": {"1:0": [5.396, 5.113, 4.831, 4.266, 3.925, 3.584, 3.243, 3.298, 3.108, 2.918, 2.524, 2.524, 2.524, 2.524, 2.524, 2.524, 2.524, 2.524, 2.524, 2.524, 2.524], "1:1": [5.05, 5.05, 4.529, 4.008, 3.609, 3.429, 3.249, 3.068, 1.447, 2.657, 2.458, 2.259, 2.06, 1.724, 1.389, 1.663, 1.191, 0.719, 0.247, 0.247, 0.247], "1:2": [4.707, 4.707, 4.441, 4.239, 3.832, 3.508, 3.24, 3.025, 2.676, 2.439, 2.235, 2.036, 1.791, 1.558, 1.343, 1.15, 0.874, 0.627, 0.409, 0.361, 0.361], "1:3": [4.225, 4.225, 4.225, 3.988, 3.689, 3.404, 3.109, 2.82, 2.558, 2.308, 2.069, 1.846, 1.588, 1.343, 1.119, 0.885, 0.608, 0.379, 0.077, -0.096, -0.517], "1:4": [4.044, 4.044, 4.044, 3.686, 3.374, 3.114, 2.852, 2.584, 2.343, 2.11, 1.887, 1.667, 1.404, 1.159, 0.925, 0.661, 0.392, 0.12, -0.225, -0.367, -0.58], "2:0": [5.1, 4.768, 4.345, 4.068, 3.772, 3.479, 3.157, 2.844, 2.59, 2.404, 2.169, 1.899, 1.635, 1.388, 1.194, 0.931, 0.677, 0.447, 0.173, 0.173, 0.173], "2:1": [4.647, 4.647, 4.231, 3.957, 3.665, 3.398, 3.036, 2.73, 2.479, 2.257, 2.011, 1.757, 1.502, 1.266, 1.065, 0.791, 0.466, 0.267, -0.026, -0.209, -0.209], "2:2": [4.305, 4.305, 3.993, 3.757, 3.477, 3.206, 2.891, 2.577, 2.305, 2.075, 1.855, 1.581, 1.322, 1.075, 0.835, 0.559, 0.296, 0.076, -0.219, -0.428, -0.428], "2:3": [3.755, 3.755, 3.755, 3.524, 3.263, 3.001, 2.702, 2.389, 2.132, 1.888, 1.659, 1.4, 1.137, 0.924, 0.713, 0.462, 0.163, -0.07, -0.363, -0.571, -0.968], "2:4": [3.55, 3.55, 3.55, 3.252, 2.977, 2.763, 2.481, 2.191, 1.925, 1.728, 1.506, 1.25, 1.003, 0.78, 0.56, 0.285, -0.021, -0.304, -0.591, -0.787, -1.123], "3:0": [4.563, 4.224, 3.931, 3.626, 3.325, 3.014, 2.695, 2.399, 2.102, 1.899, 1.684, 1.458, 1.253, 1.01, 0.805, 0.538, 0.266, -0.015, -0.323, -0.323, -0.323], "3:1": [3.757, 3.757, 3.567, 3.333, 3.068, 2.79, 2.485, 2.155, 1.855, 1.612, 1.391, 1.152, 0.928, 0.724, 0.527, 0.264, -0.065, -0.292, -0.587, -0.855, -0.855], "3:2": [3.447, 3.447, 3.297, 3.073, 2.859, 2.595, 2.313, 1.973, 1.668, 1.408, 1.186, 0.936, 0.701, 0.483, 0.236, -0.019, -0.26, -0.544, -0.819, -1.012, -1.012], "3:3": [3.073, 3.073, 3.073, 2.878, 2.685, 2.44, 2.148, 1.83, 1.53, 1.264, 1.048, 0.818, 0.581, 0.374, 0.174, -0.065, -0.389, -0.617, -0.94, -1.156, -1.546], "3:4": [2.828, 2.828, 2.828, 2.556, 2.349, 2.146, 1.9, 1.544, 1.216, 0.973, 0.773, 0.544, 0.32, 0.126, -0.068, -0.312, -0.631, -0.895, -1.224, -1.418, -1.858], "4:0": [3.5, 3.068, 2.915, 2.636, 2.341, 1.974, 1.647, 1.42, 0.958, 0.689, 0.478, 0.183, 0.04, -0.218, -0.413, -0.684, -0.99, -1.138, -1.314, -1.314, -1.314], "4:1": [2.268, 2.268, 2.196, 2.037, 1.838, 1.627, 1.337, 1.025, 0.597, 0.339, 0.146, -0.05, -0.245, -0.303, -0.546, -0.616, -0.851, -0.937, -1.437, -1.444, -1.444], "4:2": [2.124, 2.151, 2.082, 2.028, 1.854, 1.612, 1.314, 0.872, 0.449, 0.217, 0.046, -0.159, -0.235, -0.453, -0.567, -0.802, -0.883, -0.888, -1.299, -0.747, -0.747], "4:3": [2.088, 2.088, 2.088, 1.974, 1.857, 1.691, 1.249, 0.836, 0.382, 0.175, 0.116, -0.094, -0.289, -0.339, -0.462, -0.642, -0.886, -0.994, -1.252, -1.532, -1.532], "4:4": [2.0, 2.0, 2.0, 1.941, 1.809, 1.587, 1.286, 0.837, 0.342, 0.168, 0.06, -0.075, -0.279, -0.335, -0.497, -0.639, -0.771, -0.862, -1.106, -1.235, -1.538]}}''')
CFB_CF = {'pts': (2, .85, .15, 10, 1), 'ep': (3, .8, .15, 10, .028), 'er': (4, .8, .15, 10, .018), 'sr': (2.2, .85, 0, 14, .0075), 'plays': (4, .6, 0, 0, 0)}  # pull to prior, carry-over, two-years-ago weight, returning-production weight, scale
CFB_HF = {'pts': 2.6, 'ep': .03, 'er': .01, 'sr': .008, 'plays': 0}

def cfb_csv(rel, **kw):
    import urllib.request, io
    p = path(os.path.basename(rel))
    if not os.path.exists(p):
        for i in range(3):
            try:
                with urllib.request.urlopen(CFB_RAW + rel, timeout=180) as r: b = r.read()
                open(p, 'wb').write(b); break
            except Exception as e:
                if i == 2: raise
    return pd.read_csv(p, low_memory=False, **kw)

def cfb_ep(dn, ds, yl):
    K = list(CFB_K['ep']); G = np.array([CFB_K['ep'][k] for k in K]); ix = {k: i for i, k in enumerate(K)}
    i = np.array([ix.get(f'{int(a)}:{int(c)}', 0) for a, c in zip(np.clip(dn, 1, 4), np.digitize(np.clip(ds, 1, 20), [3, 5, 8, 11]))]); y = np.clip(yl, 0, 100) / 5; l = np.floor(y).astype(int); u = np.minimum(l + 1, 20); w = y - l
    return G[i, l] * (1 - w) + G[i, u] * w

def cfb_plays(season, G):  # one row per scrimmage play: who had the ball, yards, value, success, passer
    d = cfb_csv(f'player_stats/csv/player_stats_{season}.csv'); d['game_id'] = d.game_id.astype(str); d = d[d.game_id.isin(G) & d.down.between(1, 4)]
    if not len(d): return None
    pas = d.completion_player_id.notna() | d.incompletion_player_id.notna() | d.sack_taken_player_id.notna() | d.interception_thrown_player_id.notna(); ru = d.rush_player_id.notna() & ~pas
    x = d[pas | ru].copy(); x['pas'] = pas[pas | ru].astype(int); x['int'] = x.interception_thrown_player_id.notna().astype(int)
    x['yd'] = np.where(x.sack_taken_stat.notna(), -x.sack_taken_stat.abs(), np.where(x.rush_yds.notna() & (x.pas == 0), x.rush_yds, x.completion_yds.fillna(0))); x['yd'] = x.yd.fillna(0).clip(-20, 99)
    ds = x.distance.where(x.distance > 0, x.yards_to_goal).clip(1, 30); yl = x.yards_to_goal.clip(1, 99); ny = yl - x.yd; fd = x.yd >= ds; nd = np.where(fd, 1, x.down + 1); nds = np.where(fd, np.minimum(10, np.maximum(ny, 1)), ds - x.yd)
    e0 = cfb_ep(x.down.values, ds.values, yl.values); e1 = cfb_ep(np.minimum(nd, 4), nds, ny.clip(1, 99).values); opp = -cfb_ep(np.ones(len(x)), np.full(len(x), 10), (100 - ny.clip(1, 99)).values)
    e1 = np.where(ny <= 0, 6.97, np.where(nd > 4, opp, e1)); x['epa'] = np.where(x.int == 1, -2.0, np.clip(e1 - e0, -4.5, 4.5))
    x['suc'] = ((x.yd >= np.select([x.down == 1, x.down == 2], [.5 * ds, .7 * ds], ds)) & (x.int == 0)).astype(int)
    df = (x.team_score - x.opponent_score).abs(); x['live'] = ~((x.period == 2) & (df > 38) | (x.period == 3) & (df > 28) | (x.period >= 4) & (df > 22))
    x['pid'] = x.completion_player_id.fillna(x.incompletion_player_id).fillna(x.sack_taken_player_id).fillna(x.interception_thrown_player_id)
    x['pn'] = x.completion_player.fillna(x.incompletion_player).fillna(x.sack_taken_player).fillna(x.interception_thrown_player)
    # the source lists the DEFENSE as the team on many sacks and interceptions: use the passer's real team
    c = x[x.completion_player_id.notna()]; cm = c.groupby(['game_id', 'pid']).team.agg(lambda v: v.mode()[0]).to_dict(); sn = c.groupby('pid').team.agg(lambda v: v.mode()[0]).to_dict(); mt = x.groupby('game_id').team.agg(set).to_dict()
    x['team'] = [(lambda r: r if r and r in mt[g] else t)((cm.get((g, p)) or sn.get(p)) if p == p and ps else None) for g, p, t, ps in zip(x.game_id, x.pid, x.team, x.pas)]
    return x

def build_cfb(S):
    stp = os.path.join(OUT, 'cfb_state.json'); stp = stp if os.path.exists(stp) else 'cfb_state.json'
    if not os.path.exists(stp): raise RuntimeError('cfb_state.json is missing')
    ST = json.load(open(stp)); P1, P2 = ST.get(str(S - 1)), ST.get(str(S - 2))
    if not P1: raise RuntimeError(f'no {S - 1} ratings in cfb_state.json')
    sc = cfb_csv(f'schedules/csv/cfb_schedules_{S}.csv', encoding='utf-8', encoding_errors='replace'); sc = sc[(sc.home_division == 'fbs') | (sc.away_division == 'fbs')]
    key = lambda n: 'SJ' if str(n).startswith('San Jos') else str(n)
    G = {}
    for r in sc.itertuples():
        nn = lambda v: None if v != v else v
        G[str(r.game_id)] = dict(id=str(r.game_id), wk=int(r.week) + (0 if r.season_type == 'regular' else 20), t=pd.Timestamp(r.start_date).timestamp() / 86400, h=str(int(r.home_id)), a=str(int(r.away_id)), hs=nn(r.home_points), **{'as': nn(r.away_points)}, neutral=bool(r.neutral_site), ch='FCS' if r.home_division != 'fbs' else (nn(r.home_conference) or 'x'), ca='FCS' if r.away_division != 'fbs' else (nn(r.away_conference) or 'x'), hn=key(r.home_team), an=key(r.away_team), hN=r.home_team, aN=r.away_team)
    nm, name, conf = {}, {}, {}
    for g in G.values(): nm[g['hn']] = g['h']; nm[g['an']] = g['a']; name[g['h']] = g['hN']; name[g['a']] = g['aN']; conf[g['h']] = g['ch']; conf[g['a']] = g['ca']
    done = {k: g for k, g in G.items() if g['hs'] is not None and g['as'] is not None}
    x = cfb_plays(S, done); M, qg, prod = {}, [], {}
    if x is not None:
        x['tid'] = x.team.map(lambda t: nm.get(key(t))); x = x[x.tid.notna()]; k = ['game_id', 'tid']; q = x[x.live]; p, r = q[q.pas == 1], q[q.pas == 0]; A = pd.DataFrame({'n': q.groupby(k).size(), 'np': p.groupby(k).size(), 'nr': r.groupby(k).size(), 'ep': p.groupby(k).epa.sum(), 'er': r.groupby(k).epa.sum(), 'sr': q.groupby(k).suc.sum(), 'plays': x.groupby(k).size()}).fillna(0)
        for (g, t), a in A.iterrows():
            if a.n >= 15: M[(g, t)] = dict(ep=a.ep / max(a.np, 8), er=a.er / max(a.nr, 8), sr=a.sr / a.n, plays=a.plays)
        z = x[x.pas == 1].groupby(k + ['pid', 'pn']).agg(db=('epa', 'size'), e=('epa', 'sum')).reset_index()
        qg = sorted([(done[r.game_id]['t'], r.tid, str(int(r.pid)), r.pn, int(r.db), float(r.e), r.game_id) for r in z.itertuples()])
        for c, w, l in (('rush_player_id', 'rush_yds', 'r'), ('reception_player_id', 'reception_yds', 'c')):
            for (t, pid), y in x[x[c].notna()].groupby(['tid', c])[w].sum().items(): prod.setdefault(t, {}).setdefault(l, {})[str(int(pid))] = max(0, int(y))
        for r in z.groupby(['tid', 'pid']).db.sum().items(): prod.setdefault(r[0][0], {}).setdefault('p', {})[str(int(r[0][1]))] = int(r[1])
    # returning production and transfers from the official rosters
    ret, moves = {}, {}
    try:
        ro = cfb_csv(f'rosters/csv/cfb_rosters_{S}.csv'); ro = ro[ro.athlete_id.notna()]; now = {}; rn = {}
        for r in ro.itertuples():
            t = nm.get(key(r.team));
            if t: now[str(int(r.athlete_id))] = t; rn[str(int(r.athlete_id))] = (f'{r.first_name} {r.last_name}', r.position)
        for t, pr in P1.get('prod', {}).items():
            a = b = 0
            for l, w in (('r', .25), ('c', .35), ('p', .4)):
                y = pr.get(l, {}); tot = sum(y.values()) or 1; a += w * sum(v for i, v in y.items() if now.get(i) == t) / tot if y else 0
                for i, v in y.items():
                    if now.get(i) and now[i] != t and v >= (60 if l == 'p' else 150): moves.setdefault(now[i], []).append([rn[i][0], rn[i][1] if rn[i][1] == rn[i][1] else '', t, l, int(v)]); moves.setdefault('-' + t, []).append([rn[i][0], rn[i][1] if rn[i][1] == rn[i][1] else '', now[i], l, int(v)])
            ret[t] = a
    except Exception as e: print('college rosters:', e)
    T = sorted({g[s] for g in G.values() for s in ('h', 'a')} | set(P1['ends']['pts'])); I = {t: i for i, t in enumerate(T)}; N = len(T); L = sorted(done.values(), key=lambda g: g['t'])
    arr = lambda e: np.array([e.get(t, [0, 0]) for t in T], float).T.reshape(-1) if e else None
    prior, dat, avg0 = {}, {}, {}
    grp = {}
    for t, c in conf.items(): grp.setdefault(c, []).append(I[t])
    for m, (lam, rho, r2, kr, sc_) in CFB_CF.items():
        E1 = arr(P1['ends'][m]); E2 = arr(P2['ends'].get(m)) if P2 else None; P = rho * E1; kn = np.abs(E1[:N]) + np.abs(E1[N:]) > 0
        for c, ts in grp.items():
            ts = np.array(ts); kk = ts[kn[ts]]
            if not len(kk): continue
            for o in (0, N): mu = E1[kk + o].mean(); P[ts + o] = mu + rho * np.where(kn[ts], E1[ts + o] - mu, 0) * (.7 if c == 'FCS' else 1)
        if r2 and E2 is not None: b = kn & (np.abs(E2[:N]) > 0) & (np.abs(E1[:N]) > 0); b = np.r_[b, b]; P = np.where(b, P + r2 * (E2 - E1), P)
        if kr:
            for t, v in ret.items():
                if t in I: P[I[t]] += sc_ * kr * (v - .55)
        prior[m] = P; avg0[m] = P1['avg'][m]; rows = []
        for g in L:
            a, b = (float(g['hs']), float(g['as'])) if m == 'pts' else ((M.get((g['id'], g['h'])) or {}).get(m), (M.get((g['id'], g['a'])) or {}).get(m))
            if a is not None and b is not None: rows.append((I[g['h']], I[g['a']], a, b, 0 if g['neutral'] else CFB_HF[m] / 2, g['t']))
        dat[m] = np.array(rows) if rows else np.zeros((0, 6))
    def solve(m, asof):
        D = dat[m]; D = D[D[:, 5] < asof] if len(D) else D; n = len(D); av = avg0[m] if n == 0 else (D[:, 2:4].mean() * n + avg0[m] * 120) / (n + 120)
        if n == 0: return prior[m], av, np.zeros(N)
        lam = CFB_CF[m][0]; h, a = D[:, 0].astype(int), D[:, 1].astype(int); A = np.zeros((2 * N, 2 * N)); b = np.zeros(2 * N)
        for o, d, y in ((h, a + N, D[:, 2] - av - D[:, 4]), (a, h + N, D[:, 3] - av + D[:, 4])):
            np.add.at(A, (o, o), 1); np.add.at(A, (d, d), 1); np.add.at(A, (o, d), 1); np.add.at(A, (d, o), 1); np.add.at(b, o, y); np.add.at(b, d, y)
        A[np.diag_indices(2 * N)] += lam; c = np.zeros(N); np.add.at(c, h, 1); np.add.at(c, a, 1); return np.linalg.solve(A, b + lam * prior[m]), av, c
    K, REP, TAU = 250, -.05, 500; Q0 = P1.get('qb', {}); T0 = P1['T0']; mains = {t: [tuple(v) for v in L_] for t, L_ in P1.get('main', {}).items()}; qn = {}
    byq = {}
    for t, tid, pid, pn, db, e, gid in qg: byq.setdefault(pid, []).append((t, db, e)); qn[pid] = pn
    top = {}
    for r in qg:
        if (r[6], r[1]) not in top or r[4] > top[(r[6], r[1])][4]: top[(r[6], r[1])] = r
    cur = {}
    for r in sorted(top.values()): cur.setdefault(r[1], []).append((r[0], r[2]))
    def val(pid, t):
        n = e = 0.
        if pid in Q0: w = np.exp(-(t - T0) / TAU); n = Q0[pid][0] * w; e = Q0[pid][1] * w
        for tt, d, x_ in byq.get(pid, ()):
            if tt < t: w = np.exp(-(t - tt) / TAU); n += w * d; e += w * x_
        return (e + K * REP) / (n + K)
    def qbs(t):
        o = {}
        for tid, c in cur.items():
            c = [z for z in c if z[0] < t]
            if not c: continue
            l = [z for z in mains.get(tid, []) + c if t - z[0] < 400]; w = np.array([np.exp(-(t - z[0]) / 250) for z in l]); em = float((w * np.array([val(z[1], t) for z in l])).sum() / w.sum()); v = val(c[-1][1], t); o[tid] = (v - em, c[-1][1], sum(z[1] == c[-1][1] for z in c), len(c))
        return o
    C, Ct = CFB_K['C']['m'], CFB_K['C']['t']; snaps = []; weeks = {}
    for g in G.values(): weeks[g['wk']] = min(weeks.get(g['wk'], 9e9), g['t'])
    lastdone = max((g['t'] for g in L), default=0); cuts = sorted({v - .25 for v in weeks.values() if v - .25 <= lastdone + .5} | {lastdone + .5}); last = None
    for t in cuts:
        s = {m: solve(m, t) for m in CFB_CF}; q = qbs(t); o = np.zeros(N); d = np.zeros(N); v = np.zeros(N)
        for m in ('pts', 'ep', 'er', 'sr'): o += C[m][0] * s[m][0][:N]; d += C[m][1] * s[m][0][N:]; v += Ct[m] * (s[m][0][:N] + s[m][0][N:])
        v += Ct['plays'] * (s['plays'][0][:N] + s['plays'][0][N:]); qa = {t_: C['qb'] * z[0] for t_, z in q.items()}
        for t_, z in qa.items(): o[I[t_]] += z
        fc = [I[t_] for t_, c in conf.items() if c == 'FCS']
        snaps.append(dict(t=int(t * 86400000), c=rd(Ct['c0'] + 2 * s['pts'][1], 2), avg=rd(s['pts'][1], 2), f=[rd(o[fc].mean(), 2), rd(d[fc].mean(), 2), rd(v[fc].mean(), 2)] if fc else [-12, 12, 0], r={t_: [rd(o[I[t_]], 2), rd(d[I[t_]], 2), rd(v[I[t_]], 2), int(s['pts'][2][I[t_]])] for t_ in conf})); last = (s, q)
    s, q = last; rk = lambda m, o, hi: {t: i + 1 for i, t in enumerate(sorted([t for t in conf if conf[t] != 'FCS'], key=lambda t: (-1 if hi else 1) * s[m][0][I[t] + o]))}
    R = dict(pO=rk('ep', 0, 1), pD=rk('ep', N, 0), rO=rk('er', 0, 1), rD=rk('er', N, 0), sO=rk('sr', 0, 1), sD=rk('sr', N, 0)); info = {}
    for t in conf:
        if conf[t] == 'FCS': continue
        z = q.get(t); info[t] = dict(rk=[R[k_][t] for k_ in ('pO', 'pD', 'rO', 'rD', 'sO', 'sD')], ret=rd(ret[t], 2) if t in ret else None, qb=[qn.get(z[1], ''), z[1], z[2], z[3], rd(C['qb'] * z[0], 1)] if z else None, inn=sorted(moves.get(t, []), key=lambda m_: -m_[4])[:8], out=sorted(moves.get('-' + t, []), key=lambda m_: -m_[4])[:8])
    dump('cfb_model.json', dict(v=1, season=S, built=int(datetime.datetime.now(datetime.timezone.utc).timestamp() * 1000), through=int(lastdone * 86400000), hfa=rd(C['hfa'] + C['yr'] * (S - 2018) / 10, 2), c0=rd(C['c0'], 2), games=len(L), plays=0 if x is None else int(len(x)), snaps=snaps, info=info, names={t: name.get(t, '') for t in {m_[2] for v_ in info.values() for m_ in v_['inn'] + v_['out']}}))
    if len(L) > 200:  # what next season will start from
        end = max(g['t'] for g in L) + 1; q1 = {}
        for pid in set(Q0) | set(byq):
            n = e = 0.
            if pid in Q0: w = np.exp(-(end - T0) / TAU); n = Q0[pid][0] * w; e = Q0[pid][1] * w
            for tt, d_, x_ in byq.get(pid, ()): w = np.exp(-(end - tt) / TAU); n += w * d_; e += w * x_
            if n >= 8: q1[pid] = [rd(n, 1), rd(e, 1)]
        ST[str(S)] = dict(T0=end, avg={m: float(s[m][1]) for m in CFB_CF}, ends={m: {t: [rd(s[m][0][I[t]], 4), rd(s[m][0][I[t] + N], 4)] for t in T} for m in CFB_CF}, qb=q1, main={t: [[rd(z[0], 1), z[1]] for z in c] for t, c in cur.items()}, prod=prod)
        for k_ in [k_ for k_ in ST if int(k_) < S - 2]: del ST[k_]
    dump('cfb_state.json', ST); return len(L)

try: n_ = build_cfb(SEASON); meta['sources']['cfb'] = {'ok': True, 'games': n_}
except Exception as ex: meta['sources']['cfb'] = {'ok': False, 'note': str(ex)[:160]}


# ================= NFL HISTORY DATABASE =================
# hist_games.json   every game 1920-now   (1920-1998: FiveThirtyEight nfl-elo-game, MIT licence; 1999-now: nflverse schedules, CC BY 4.0, which match it on all 5,852 shared games)
# hist_teams.json   team seasons 1999-now with efficiency   ·   hist_players.json   player seasons 1999-now   ·   hist_draft.json   draft picks 1980-now
# Older seasons never change, so each run downloads and replaces the current season only. avail.json = official injury report + roster status.
NVR = 'https://github.com/nflverse/nflverse-data/releases/download/'
HFIX = {'LA': 'LAR', 'STL': 'LAR', 'SD': 'LAC', 'OAK': 'LV', 'WAS': 'WSH', 'JAC': 'JAX'}
hfix = lambda t: HFIX.get(t, t)
def hget(url, **kw):
    import urllib.request
    p = path(os.path.basename(url))
    if not os.path.exists(p) or os.path.getsize(p) < 500:
        for i in range(3):
            try:
                with urllib.request.urlopen(url, timeout=180) as r: b = r.read()
                open(p, 'wb').write(b); break
            except Exception:
                if i == 2: raise
    return pd.read_csv(p, low_memory=False, **kw)
def hload(name):
    for f in (os.path.join(OUT, name), name):
        if os.path.exists(f): return json.load(open(f))
    raise RuntimeError(name + ' is missing')
nz = lambda v, d=None: None if v != v or v is None else (int(v) if d is None else round(float(v), d))
DAY0 = pd.Timestamp('1920-01-01')
def hist_game_rows(g, T):
    out = []
    for r in g.itertuples():
        if r.home_score != r.home_score: continue
        roof = {'outdoors': 0, 'open': 1, 'closed': 2, 'dome': 3}.get(r.roof); rd_ = nz(r.home_rest - r.away_rest) if r.home_rest == r.home_rest and r.away_rest == r.away_rest else None
        out.append([(pd.Timestamp(r.gameday) - DAY0).days, int(r.week), {'REG': 0, 'WC': 1, 'DIV': 2, 'CON': 3, 'SB': 4}[r.game_type], T.index(hfix(r.home_team)), T.index(hfix(r.away_team)), int(r.home_score), int(r.away_score), 1 if r.location == 'Neutral' else 0, nz(-r.spread_line, 1), nz(r.total_line, 1), nz(r.overtime), roof, nz(r.temp), nz(r.wind), rd_, r.home_coach if r.home_coach == r.home_coach else '', r.away_coach if r.away_coach == r.away_coach else ''])
    return out
def hist_team_rows(s):  # one row per team season, offense and defense, per play and per game
    s = s[s.season_type == 'REG'].copy()
    for c in ('team', 'opponent_team'): s[c] = s[c].map(hfix)
    s['pl'] = s.attempts + s.sacks_suffered; s['yd'] = s.passing_yards - s.sack_yards_lost.abs() + s.rushing_yards; s['to'] = s.passing_interceptions + s.fumbles_lost_total
    ag = lambda k: s.groupby(k).agg(g=('week', 'nunique'), pe=('passing_epa', 'sum'), re=('rushing_epa', 'sum'), pl=('pl', 'sum'), ca=('carries', 'sum'), yd=('yd', 'sum'), to=('to', 'sum'), sk=('sacks_suffered', 'sum'))
    o, d = ag('team'), ag('opponent_team'); out = []
    for t in o.index:
        a, b = o.loc[t], d.loc[t]; f = lambda x: [round(float(x.pe / max(x.pl, 1)), 3), round(float(x.re / max(x.ca, 1)), 3), round(float((x.pe + x.re) / max(x.pl + x.ca, 1)), 3), round(float(x.yd / max(x.pl + x.ca, 1)), 2), round(float(x.to / x.g), 2), round(float(x.pl / max(x.pl + x.ca, 1)), 3)]
        out.append([t, int(a.g), *f(a), *f(b)])
    return out
PF_ = ['games', 'attempts', 'completions', 'passing_yards', 'passing_tds', 'passing_interceptions', 'carries', 'rushing_yards', 'rushing_tds', 'targets', 'receptions', 'receiving_yards', 'receiving_tds', 'def_tackles_solo', 'def_sacks', 'def_interceptions', 'passing_epa', 'rushing_epa', 'receiving_epa']
def hist_player_rows(s, names, keep=(), eid=None):
    s = s[(s.season_type == 'REG') & s.player_display_name.notna() & s.player_id.astype(str).str.match(r'^\d\d-\d+$')].copy(); s[PF_] = s[PF_].fillna(0); k = (s.attempts >= 20) | (s.carries >= 25) | (s.targets >= 20) | (s.def_sacks >= 2.5) | (s.def_interceptions >= 2) | (s.def_tackles_solo >= 45) | (s.player_id.isin(keep) & (s[PF_[1:]].abs().sum(axis=1) > 0)); out = []  # keep = players with at least one regular season: all their seasons count
    for r in s[k].itertuples():
        old = names.get(r.player_id, ['', '', 0]); names[r.player_id] = [r.player_display_name, r.position if r.position == r.position else '', int((eid or {}).get(r.player_id) or old[2] or 0)]; v = [getattr(r, f) for f in PF_]; v = [round(float(x), 1) if f in ('def_sacks', 'passing_epa', 'rushing_epa', 'receiving_epa') else int(x) for x, f in zip(v, PF_)]; v = [int(x) if x == int(x) else x for x in v]
        while v and v[-1] == 0: v.pop()
        out.append([r.player_id, hfix(r.recent_team), *v])
    return out
def hput(D, y, rows, now):  # a season is replaced only when something in it changed, so quiet days add nothing to the repository
    rows = json.loads(json.dumps(rows))
    if D['s'].get(str(y)) != rows: D['s'][str(y)] = rows; D['built'] = now; D['_ch'] = 1
def hsave(name, D):
    json.dumps(D, allow_nan=False)  # a blank value would make the file unreadable in the browser: stop here and keep the old one
    if D.pop('_ch', 0) or not os.path.exists(os.path.join(OUT, name)): dump(name, D)
def build_hist(S):
    now = int(datetime.datetime.now(datetime.timezone.utc).timestamp() * 1000); G = hload('hist_games.json'); g = hget(NVR + 'schedules/games.csv'); n = 0
    for y in (S - 1, S):
        rows = hist_game_rows(g[g.season == y], G['T'])
        if rows and len(rows) >= len(G['s'].get(str(y), [])): hput(G, y, rows, now); n = len(rows)
    hsave('hist_games.json', G)
    try:
        H = hload('hist_teams.json'); r = hist_team_rows(hget(NVR + f'stats_team/stats_team_week_{S}.csv'))
        if len(r) >= 30: hput(H, S, r, now)
        hsave('hist_teams.json', H); P = hload('hist_players.json'); ro = hget(NVR + f'weekly_rosters/roster_weekly_{S}.csv'); ro = ro[ro.espn_id.notna()]; eid = dict(zip(ro.gsis_id, ro.espn_id)); r = hist_player_rows(hget(NVR + f'stats_player/stats_player_reg_{S}.csv'), P['n'], set(P['n']), eid)
        if len(r) >= 50: hput(P, S, r, now)
        hsave('hist_players.json', P)
    except Exception as e: print('history teams/players:', e)
    try:
        if not os.path.exists(os.path.join(OUT, 'hist_draft.json')): dump('hist_draft.json', hload('hist_draft.json'))
    except Exception as e: print('draft:', e)
    return n
def build_avail(S):  # second source for availability, straight from the league's own reports
    ro = hget(NVR + f'weekly_rosters/roster_weekly_{S}.csv'); inj = hget(NVR + f'injuries/injuries_{S}.csv'); w = int(ro.week.max()); ro = ro[(ro.week == w) & ro.espn_id.notna()]; iw = int(inj.week.max()); inj = inj[inj.week == iw]
    rep = {r.gsis_id: r for r in inj.itertuples()}; P = {}; lab = {'RES': 'Reserve list', 'DEV': 'Practice squad', 'INA': 'Inactive last game', 'PUP': 'PUP list', 'NFI': 'NFI list', 'SUS': 'Suspended', 'EXE': 'Exempt list'}; pr = {'Did Not': 'Did not practice', 'Limited': 'Limited', 'Full Pa': 'Full'}
    for r in ro.itertuples():
        i = rep.get(r.gsis_id); st = lab.get(r.status, ''); st = 'Injured reserve' if r.status == 'RES' and str(r.status_description_abbr) in ('R01', 'R48') else st
        if not st and i is None: continue
        s_ = lambda v: '' if v != v or v is None else str(v)
        P[str(int(r.espn_id))] = [r.full_name, hfix(r.team), r.position, st, s_(i.report_status) if i is not None else '', pr.get(s_(i.practice_status)[:7], '') if i is not None else '', s_(i.report_primary_injury) or s_(i.practice_primary_injury) if i is not None else '', s_(getattr(i, 'date_modified', None)) if i is not None else '']
    json.dumps(P, allow_nan=False); dump('avail.json', {'v': 1, 'season': S, 'rosterWeek': w, 'reportWeek': iw, 'built': int(datetime.datetime.now(datetime.timezone.utc).timestamp() * 1000), 'p': P}); return len(P)

try: n_ = build_hist(SEASON); meta['sources']['history'] = {'ok': True, 'games': n_}
except Exception as ex: meta['sources']['history'] = {'ok': False, 'note': str(ex)[:160]}
try: n_ = build_avail(SEASON); meta['sources']['availability'] = {'ok': True, 'players': n_}
except Exception as ex: meta['sources']['availability'] = {'ok': False, 'note': str(ex)[:160]}

meta['sources']['participation'] = {'ok': False, 'note': 'nflverse has not published coverage participation data for this season'}
dump('meta.json', meta)
print(json.dumps(meta, indent=1))
