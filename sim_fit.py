"""Gridiron Lab: refits the NFL simulator's league-wide behaviour (GLS_SIM in index.html) from nflverse play-by-play (CC BY 4.0).
  1. put play_by_play_2010.csv.gz ... play_by_play_<year>.csv.gz in a folder named nv
     from https://github.com/nflverse/nflverse-data/releases/tag/pbp
  2. python sim_fit.py 2026 fit.json      (use the last finished season)
  3. paste the contents of fit.json over the {...} after "const GLS_SIM = " in index.html, then run  node sim_tests.js
Only seasons up to the one named are read, recent ones weigh more (half-life 3 seasons), so any later season is a genuine out-of-sample test.
Needs pandas and numpy. Once a year, after the season, is enough."""
import pandas as pd,numpy as np,json,sys
FX={'LA':'LAR','WAS':'WSH','OAK':'LV','SD':'LAC','STL':'LAR'}
PBP='game_id play_id season week season_type home_team away_team posteam defteam qtr down ydstogo yardline_100 half_seconds_remaining game_seconds_remaining quarter_seconds_remaining score_differential play_type play_type_nfl yards_gained pass rush pass_attempt rush_attempt sack complete_pass incomplete_pass interception fumble_lost fumble qb_kneel qb_spike qb_scramble qb_dropback penalty penalty_type penalty_team penalty_yards touchdown pass_touchdown rush_touchdown td_team field_goal_attempt field_goal_result kick_distance punt_attempt punt_blocked return_yards first_down first_down_penalty first_down_pass first_down_rush third_down_converted third_down_failed fourth_down_converted fourth_down_failed fixed_drive fixed_drive_result series series_result drive_time_of_possession drive_ended_with_score timeout timeout_team posteam_timeouts_remaining defteam_timeouts_remaining no_huddle out_of_bounds air_yards yards_after_catch passing_yards rushing_yards receiving_yards safety extra_point_attempt extra_point_result two_point_attempt two_point_conv_result roof temp wind spread_line total_line home_coach away_coach special_teams_play kickoff_attempt aborted_play wp home_score away_score desc touchback lateral_reception end_clock_time time passer_player_id fumble_recovery_1_team order_sequence sp goal_to_go'.split()
def load(y):
    f=f'nv/play_by_play_{y}.csv.gz'; h=pd.read_csv(f,nrows=1).columns; d=pd.read_csv(f,usecols=[c for c in PBP if c in h],low_memory=False)
    for c in d.select_dtypes('float64'):
        if c!='play_id': d[c]=d[c].astype('float32')
    for c in ['home_team','away_team','posteam','defteam','penalty_team','td_team','timeout_team','fumble_recovery_1_team']: d[c]=d[c].replace(FX)
    d['desc']=d.desc.fillna(''); return d
OPRE={'False Start','Delay of Game','Illegal Formation','Illegal Shift','Illegal Motion','Offensive Too Many Men on Field','Offensive 12 On-field','Illegal Substitution'}
OHOLD={'Offensive Holding'}
DPRE={'Defensive Offside','Neutral Zone Infraction','Encroachment','Defensive 12 On-field','Defensive Too Many Men on Field','Defensive Delay of Game'}
DCOV={'Defensive Pass Interference','Defensive Holding','Illegal Contact'}
DROUGH={'Roughing the Passer','Unnecessary Roughness','Face Mask (15 Yards)','Face Mask','Horse Collar Tackle','Taunting','Unsportsmanlike Conduct','Personal Foul','Roughing the Kicker','Lowering the Head to Initiate Contact','Lowering the Head to Make Forcible Contact','Disqualification'}
def flag(d): return (d.penalty==1)&d.penalty_team.notna()&~d.desc.str.contains('offsetting',case=False)
def prep(d):
    d=d.copy(); d['pyd']=d.penalty_yards.fillna(0); pt=d.penalty_type.fillna('').astype(str)
    d['fl']=flag(d); st=d.play_type.isin(['punt','kickoff','extra_point','field_goal'])|((d.special_teams_play==1)&~d.play_type.isin(['pass','run']))|d.desc.str.contains('punts|kicks ',regex=True)
    d['scr']=d.down.notna()&d.posteam.notna()&~st
    off=d.penalty_team==d.posteam
    d['pg']=np.select([~d.fl,~d.scr,off&pt.isin(OPRE),off&pt.isin(OHOLD),off,pt.isin(DPRE),pt.isin(DCOV),True],['','ST','Opre','Ohold','Ooth','Dpre','Dcov','Drough'],'')
    return d
def games(d):
    d=prep(d); o={}
    snap=d.scr&(d.play_type.isin(['pass','run','no_play'])); db=d.scr&(d.qb_dropback==1)&(d.play_type.isin(['pass','run'])); des=d.scr&(d.rush_attempt==1)&(d.qb_dropback!=1)&(d.qb_kneel!=1)&(d.play_type=='run'); cp=db&(d.complete_pass==1); scr=db&(d.qb_scramble==1)
    def c(k,m,v=None): x=d[m]; o[k]=x.groupby(['game_id','posteam','defteam']).size() if v is None else x.groupby(['game_id','posteam','defteam'])[v].sum()
    c('snap',snap); c('db',db); c('des',des); c('cp',cp); c('x20',cp&(d.yards_gained>=20)); c('scr',scr); c('scr20',scr&(d.yards_gained>=20)); c('x10',des&(d.yards_gained>=10)); c('sk',db&(d.sack==1)); c('ay',db&d.air_yards.notna(),'air_yards'); c('ayn',db&d.air_yards.notna()); c('yac',cp,'yards_after_catch'); c('deep',db&(d.air_yards>=20)); c('cy',cp,'yards_gained')
    for g in ['Opre','Ohold','Ooth','Dpre','Dcov','Drough']: c(g,d.pg==g); c(g+'y',d.pg==g,'pyd')
    r=pd.DataFrame(o).fillna(0).reset_index()
    st=d[d.pg=='ST'].groupby(['game_id','penalty_team']).agg(ST=('pyd','size'),STy=('pyd','sum')).reset_index().rename(columns={'penalty_team':'posteam'}); r=r.merge(st,on=['game_id','posteam'],how='left').fillna({'ST':0,'STy':0})
    m=d.groupby('game_id').agg(home=('home_team','first'),season=('season','first'),week=('week','first'),stype=('season_type','first'),hc=('home_coach','first'),ac=('away_coach','first'),spread=('spread_line','first'),total=('total_line','first')).reset_index()
    # neutral tempo: seconds between snaps on in-bounds plays, first three quarters, one-score-ish
    x=d[d.scr&d.play_type.isin(['pass','run'])&(d.qtr<=3)&(d.half_seconds_remaining>130)].copy(); x['n']=x.groupby(['game_id','fixed_drive']).game_seconds_remaining.shift(-1); x['dt']=x.game_seconds_remaining-x.n
    x=x[x.dt.between(15,50)&(x.incomplete_pass!=1)&(x.penalty!=1)&(x.score_differential.abs()<=10)]; t=x.groupby(['game_id','posteam']).agg(tm=('dt','sum'),tn=('dt','size')).reset_index()
    return r.merge(m,on='game_id').merge(t,on=['game_id','posteam'],how='left').fillna({'tm':0,'tn':0})
HL=3.; T=int(sys.argv[1]); FROM=2010
cols='game_id play_id season week season_type home_team posteam defteam qtr down ydstogo yardline_100 half_seconds_remaining game_seconds_remaining score_differential play_type yards_gained rush_attempt sack complete_pass incomplete_pass interception fumble_lost qb_kneel qb_spike qb_scramble qb_dropback penalty penalty_type penalty_team penalty_yards touchdown td_team field_goal_attempt field_goal_result kick_distance punt_attempt fixed_drive two_point_attempt out_of_bounds extra_point_attempt extra_point_result spread_line total_line home_coach away_coach kickoff_attempt order_sequence roof wind desc special_teams_play pass_attempt passing_yards rushing_yards'.split()
TG=[]
def read(y): d=load(y); TG.append(games(d)); d['ord']=np.arange(len(d)); d=prep(d[[c for c in cols if c in d]+['ord']]); d['w']=.5**((T-y)/HL); d['ons']=d.desc.str.contains('onside',case=False)&(d.kickoff_attempt==1); return d.drop(columns=['desc'])
D=pd.concat([read(y) for y in range(FROM,T+1)],ignore_index=True)
def r(a,n=3): return [round(float(x),n) for x in np.asarray(a).ravel()]
def state(d):
    dn,tg,y=d.down.values,d.ydstogo.values,d.yardline_100.values; s=d.half_seconds_remaining.values; q=d.qtr.values; df=d.score_differential.values
    DD=np.select([(dn==1)&(tg==10),(dn==1)&(tg>10),dn==1,(dn==2)&(tg<=2),(dn==2)&(tg<=6),(dn==2)&(tg<=10),dn==2,(dn==3)&(tg<=1),(dn==3)&(tg<=3),(dn==3)&(tg<=6),(dn==3)&(tg<=10),dn==3,(dn==4)&(tg<=1),(dn==4)&(tg<=3),(dn==4)&(tg<=6)],range(15),15)
    Z=np.select([y>=91,y>=61,y>=41,y>=21,y>=11,y>=6],range(6),6)
    b=np.select([df<=-17,df<=-9,df<=-1,df==0,df<=8,df<=16],range(6),6); a=np.select([s>900,s>300,s>120],range(3),3)
    G=np.where(q<=2,np.where(s>120,np.select([df<=-9,df>=9],[0,2],1),np.where(s>40,3,4)),np.where(q<=4,5+a*7+b,5+3)); return DD,Z,G
def onehot(ix,n,ref=None): M=np.zeros((len(ix),n)); M[np.arange(len(ix)),ix]=1; return M
def logit(X,y,w,lam=2.,it=12):  # ridge logistic; column 0 is the intercept (unpenalised)
    b=np.zeros(X.shape[1]); m=np.average(y,weights=w); b[0]=np.log(m/(1-m)); L=np.full(X.shape[1],lam); L[0]=0
    for _ in range(it):
        p=1/(1+np.exp(-X@b)); g=X.T@(w*(y-p))-L*b; H=(X*(w*p*(1-p))[:,None]).T@X+np.diag(L); s=np.linalg.solve(H,g); b+=s
        if abs(s).max()<1e-5: break
    return b
def sitfit(d,y,lam=6.):  # log-odds = b0 + down/distance + zone + game state
    DD,Z,G=state(d); X=np.c_[np.ones(len(d)),onehot(DD,16),onehot(Z,7),onehot(G,33)]; b=logit(X,np.asarray(y,float),d.w.values,lam); return dict(b=round(b[0],4),d=r(b[1:17]),z=r(b[17:24]),g=r(b[24:57]))
O={}; D['half']=np.where(D.qtr<=2,1,np.where(D.qtr<=4,2,3)); sc=D[D.scr&(D.two_point_attempt!=1)&D.down.notna()&D.yardline_100.notna()&D.score_differential.notna()]
P=sc[sc.play_type.isin(['pass','run'])&(sc.qb_kneel!=1)&(sc.qb_spike!=1)]; O['drop']=sitfit(P,P.qb_dropback==1)
B=P[P.qb_dropback==1]; O['sack']=sitfit(B,B.sack==1); N=B[B.sack!=1]; O['scr']=sitfit(N,N.qb_scramble==1); AT=N[(N.qb_scramble!=1)&(N.pass_attempt==1)]; O['int']=sitfit(AT,AT.interception==1,15); NI=AT[AT.interception!=1]; O['cmp']=sitfit(NI,NI.complete_pass==1)
O['rates']=dict(int=np.average(AT.interception==1,weights=AT.w),cmp=np.average(AT.complete_pass==1,weights=AT.w),sack=np.average(B.sack==1,weights=B.w),drop=np.average(P.qb_dropback==1,weights=P.w))
CP=NI[(NI.complete_pass==1)]; OF=CP[CP.yardline_100>20]; O['xc']=sitfit(OF,OF.yards_gained>=20)
RU=P[(P.qb_dropback!=1)&(P.rush_attempt==1)]; RO=RU[RU.yardline_100>10]; O['xr']=sitfit(RO,RO.yards_gained>=10); SCR=B[B.qb_scramble==1]
def cdf(y,w,lo,hi): y=np.clip(np.asarray(y),lo,hi).astype(int); c=np.bincount(y-lo,weights=w,minlength=hi-lo+1); c=c+.0; return np.minimum(1.,np.cumsum(c)/c.sum())
def bins(v,w,K=20):
    v=np.asarray(v,float); w=np.asarray(w,float); i=np.argsort(v,kind='stable'); v,w=v[i],w[i]; c=np.r_[0,np.cumsum(w)]/w.sum(); I=np.r_[0,np.cumsum(v*w)]/w.sum(); e=np.linspace(0,1,K+1); return np.diff(np.interp(e,c,I))*K
def dgrp(d): dn,t=d.down.values,d.ydstogo.values; return np.select([dn==1,(dn==2)&(t<=2),(dn==2)&(t<=6),(dn==2)&(t<=10),dn==2,t<=1,t<=3,t<=6,t<=10],range(9),9)
def tabs(d,lo,hi): g=dgrp(d); return [r(cdf(d.yards_gained.values[g==i],d.w.values[g==i],lo,hi),4) for i in range(10)]
ne=OF[OF.yards_gained<20]; O['cy']=dict(lo=-8,t=tabs(ne,-8,19)); nr=RO[RO.yards_gained<10]; O['ry']=dict(lo=-6,t=tabs(nr,-6,9)); sr=SCR[SCR.yardline_100>20]; O['sy']=dict(lo=-3,t=[r(cdf(sr.yards_gained,sr.w,-3,40),4)])
qs=np.linspace(0,1,21)
def wq(v,w,q=qs): v=np.asarray(v,float); w=np.asarray(w,float); i=np.argsort(v); v,w=v[i],w[i]; c=(np.cumsum(w)-.5*w)/w.sum(); return np.interp(q,c,v)
fx=OF[(OF.yards_gained>=20)&(OF.yardline_100>=70)]; O['cx']=r(bins(fx.yards_gained,fx.w,40),1); fr=RO[(RO.yards_gained>=10)&(RO.yardline_100>=70)]; O['rx']=r(bins(fr.yards_gained,fr.w,40),1)
def tilt(F,th): return 1-(1-F)**(1/np.exp(th)) if 0 else 1-np.power(1-F,np.exp(-th))   # P(Y<=y) after tilting: u'=1-(1-u)^e^th  <=>  F' = 1-(1-F)^(e^-th)
def mean_t(F,lo,th): f=tilt(np.asarray(F),th); p=np.diff(np.r_[0,f]); return (p*(np.arange(len(F))+lo)).sum()
def slope(t,lo): F=np.asarray(t); h=.15; return (np.log(mean_t(F,lo,h))-np.log(mean_t(F,lo,-h)))/(2*h)
O['cy']['a']=round(slope(cdf(ne.yards_gained,ne.w,-8,19),-8),3); O['cy']['m']=round(np.average(ne.yards_gained,weights=ne.w),3); O['ry']['a']=round(slope(cdf(nr.yards_gained,nr.w,-6,9),-6),3); O['ry']['m']=round(np.average(nr.yards_gained,weights=nr.w),3)
O['cx_m']=round(np.average(fx.yards_gained,weights=fx.w),2); O['rx_m']=round(np.average(fr.yards_gained,weights=fr.w),2); O['x0']=dict(c=round(np.average(OF.yards_gained>=20,weights=OF.w),4),r=round(np.average(RO.yards_gained>=10,weights=RO.w),4))
# near the goal line: touchdown odds by distance to go, and how yards on the non-scoring plays compare with open field
def goal(d,key,edges):
    lo=O[key]['lo']; Tt=O[key]['t']; g=dgrp(d) if len(Tt)>1 else np.zeros(len(d),int); out=[]
    for a,b in edges:
        m=d.yardline_100.between(a,b).values; x=d[m]; gg=g[m]; y=x.yardline_100.values.astype(int); w=x.w.values; yg=x.yards_gained.values; td=np.average(yg>=y,weights=w); F=np.array([Tt[i][min(len(Tt[i])-1,max(0,k-1-lo))] for i,k in zip(gg,y)]); l,h=-4.,4.
        for _ in range(40):
            th=(l+h)/2; p=np.average(np.power(np.clip(1-F,0,1),np.exp(-th)),weights=w); l,h=(th,h) if p<td else (l,th)
        nt=yg<y; act=np.average(yg[nt],weights=w[nt]); l2,h2=-1.2,1.2
        def mu(th):
            v=[]
            for i in range(len(Tt)):
                f=1-np.power(np.clip(1-np.asarray(Tt[i]),0,1),np.exp(-th)); p=np.diff(np.r_[0,f]); yy=np.arange(len(p))+lo; v.append([ (p*yy)[yy<k].sum()/max(1e-12,p[yy<k].sum()) for k in range(0,21)])
            v=np.array(v); return np.average(v[gg[nt],y[nt]],weights=w[nt])
        for _ in range(30):
            t2=(l2+h2)/2; l2,h2=(t2,h2) if mu(t2)<act else (l2,t2)
        out.append([b,round(th,3),round(t2,3)])
    return out
rz=CP[CP.yardline_100<=20]; O['cgoal']=goal(rz,'cy',[(1,2),(3,5),(6,10),(11,15),(16,20)]); O['rgoal']=goal(RU[RU.yardline_100<=10],'ry',[(1,1),(2,2),(3,5),(6,10)]); O['sgoal']=goal(SCR[SCR.yardline_100<=20],'sy',[(1,5),(6,10),(11,20)])
O['sky']=r(bins(-B[B.sack==1].yards_gained,B[B.sack==1].w,10),1)
# fumbles lost per play by kind (on plays from scrimmage)
O['fum']={k:round(float(np.average(x.fumble_lost==1,weights=x.w)),5) for k,x in dict(run=RU,rec=CP,sack=B[B.sack==1],scr=SCR).items()}
# ---- possession changes: where the next offense starts
A=D[D.posteam.notna()].copy(); A=A.sort_values(['season','ord']) 
first=A[A.down.notna()&A.yardline_100.notna()].groupby(['game_id','fixed_drive'],sort=False).agg(fy=('yardline_100','first'),fp=('posteam','first'),fh=('half','first')).reset_index(); first['fixed_drive']-=1
def nxt(x): return x.merge(first,on=['game_id','fixed_drive'],how='inner').query('fp!=posteam and fh==half')
def dtd(x): return float(np.average((x.touchdown==1)&(x.td_team==x.defteam),weights=x.w))
q11=np.linspace(0,1,11)
i=AT[AT.interception==1]; n=nxt(i[i.touchdown!=1]); O['intr']=dict(td=round(dtd(i),4),t=[r(bins(n.fy[m],n.w[m]),1) for m in (n.yardline_100>60,n.yardline_100.between(31,60),n.yardline_100<=30)])
f=P[(P.fumble_lost==1)]; n=nxt(f[f.touchdown!=1]); O['fumr']=dict(td=round(dtd(f),4),t=r(bins((n.fy-(100-n.yardline_100+n.yards_gained.fillna(0))).clip(-40,25),n.w),1))
pu=D[(D.punt_attempt==1)&D.yardline_100.notna()&(D.season>=T-7)]; n=nxt(pu[pu.touchdown!=1]); O['punt']=dict(td=round(dtd(pu),4),keep=.012,t=[r(bins(n.fy[m],n.w[m]),1) for m in [n.yardline_100.between(a,b) for a,b in ((0,39),(40,44),(45,49),(50,54),(55,59),(60,69),(70,79),(80,89),(90,99))]])
rec=D.season>=max(T-0,2024) if T>=2024 else D.season>=T-2
ko=D[(D.kickoff_attempt==1)&rec&~D.ons].copy(); ko=ko.sort_values(['season','ord']); kn=A[A.down.notna()&A.yardline_100.notna()&A.season.isin(ko.season.unique())][['season','ord','game_id','posteam','yardline_100','half']].rename(columns={'posteam':'np','yardline_100':'ny','half':'nh'}).sort_values(['season','ord'])
ko['k']=ko.season*1e6+ko.ord; kn['k']=kn.season*1e6+kn.ord; km=pd.merge_asof(ko.sort_values('k'),kn[['k','game_id','np','ny','nh']].sort_values('k'),on='k',by='game_id',direction='forward'); 
own=km[(km.np==km.posteam)&(km.nh==km.half)]; O['kick']=dict(t=r(bins(100-own.ny,own.w,40),1),td=round(float((km.touchdown==1).mean()),4),m=round(float(np.average(100-own.ny,weights=own.w)),2))
kk_=D[(D.kickoff_attempt==1)&(D.qtr==4)&(D.season>=T-7)]; kd_=-kk_.score_differential
O['ons']=[r([np.average(x.ons,weights=x.w) if len(x)>9 else 0 for x in (kk_[kk_.game_seconds_remaining.between(a+1,b)&kd_.between(-c2,-c1)] for a,b in ((0,60),(60,120),(120,180),(180,300),(300,600)))],2) for c1,c2 in ((1,8),(9,16),(17,30))]
# ---- field goals, fourth downs
fg=D[(D.field_goal_attempt==1)&D.kick_distance.notna()&(D.season>=T-5)]; X=np.c_[np.ones(len(fg)),fg.kick_distance]; b=logit(X,(fg.field_goal_result=='made').values.astype(float),fg.w.values,0.); O['fg']=dict(a=round(b[0],3),b=round(-b[1],4))
F=D[(D.down==4)&D.play_type.isin(['pass','run','punt','field_goal'])&(D.qb_kneel!=1)&D.yardline_100.notna()&D.score_differential.notna()].copy()
def st4(d):
    t,y,s,q,df=d.ydstogo.values,d.yardline_100.values,d.half_seconds_remaining.values,d.qtr.values,d.score_differential.values
    a=np.select([t<=1,t<=2,t<=3,t<=4,t<=6,t<=9,t<=12],range(7),7); z=np.select([y>=81,y>=66,y>=56,y>=46,y>=38,y>=31,y>=21,y>=11,y>=6,y>=3],range(10),10)
    e=np.select([df<=-17,df<=-9,df<=-4,df<=-1,df==0,df<=3,df<=8],range(7),7); h=np.where(q<=2,np.where(s>120,0,1),np.where(q>4,2,np.select([s>900,s>300,s>120],[2,3,4],5))); return a,z,h*8+e
go=F.play_type.isin(['pass','run']).values.astype(float); a,z,g=st4(F)
sp=np.where(F.posteam==F.home_team,1,-1)*F.spread_line.fillna(0).values; imp=(F.total_line.fillna(45).values+sp)/2; gm=F.groupby('season').total_line.transform('mean').values/2; str_=np.clip((imp-gm)/5,-2,2)
Xg=np.c_[np.ones(len(F)),onehot(a,8),onehot(z,11),onehot(g,48),onehot(np.minimum(a,3)*4+np.select([z<=2,z<=4,z<=6],range(3),3),16),str_,(F.season_type=='POST').values*1.]
bg=logit(Xg,go,F.w.values,3.); pg=1/(1+np.exp(-Xg@bg)); H=(Xg*(F.w.values*pg*(1-pg))[:,None]).T@Xg+np.eye(Xg.shape[1])*3; se=np.sqrt(np.diag(np.linalg.inv(H)))
O['go']=dict(b=round(bg[0],4),a=r(bg[1:9]),z=r(bg[9:20]),g=r(bg[20:68]),x=r(bg[68:84]),s=round(bg[84],3),po=round(bg[85],3)); print('strength',bg[84],bg[84]/se[84],'playoffs',bg[85],bg[85]/se[85])
K=F[F.play_type.isin(['punt','field_goal'])&(F.season>=T-5)]; kd=K.yardline_100.values+18; late=((K.qtr==4)&(K.half_seconds_remaining<=300)).values; u=late&(K.score_differential.between(-3,0)).values; v=late&(K.score_differential<-3).values; eh=((K.qtr==2)&(K.half_seconds_remaining<=40)).values
kk=(kd>=48)&(kd<=72); Xk=np.c_[np.ones(kk.sum()),(kd[kk]-57)/5,((kd[kk]-57)/5)**2,u[kk],v[kk],eh[kk]]; bk=logit(Xk,(K.play_type=='field_goal').values[kk].astype(float),K.w.values[kk],.5); O['fgp']=r(bk)
# coach fourth-down residuals (log-odds, shrunk) as of the end of season T
F['go']=go; F['pg']=pg; F['coach']=np.where(F.posteam==F.home_team,F.home_coach,F.away_coach); cw=.5**((T-F.season)/2.); n1=(cw*(F.go-F.pg)).groupby(F.coach).sum(); v1=(cw*F.pg*(1-F.pg)).groupby(F.coach).sum(); pass
# early-down field goals at the end of a half
E=D[D.play_type.isin(['pass','run','field_goal','qb_spike'])&(D.down<4)&(D.yardline_100<=38)&(((D.half==1)&(D.half_seconds_remaining<=30))|((D.half==2)&(D.half_seconds_remaining<=30)&D.score_differential.between(-3,0)))]; O['efg']=r([np.average(x.play_type=='field_goal',weights=x.w) for x in (E[E.half_seconds_remaining.between(a,b)] for a,b in ((0,5),(6,10),(11,16),(17,30)))])
# ---- kneel-downs
KN=D[D.down.between(1,4)&D.play_type.isin(['pass','run','qb_kneel','punt','field_goal','qb_spike'])]; k2=KN[(KN.half==2)&(KN.score_differential>0)&(KN.half_seconds_remaining<=180)]; ed=[0,20,40,60,80,100,120,150,180]
O['kn2']=[r([np.average(x.qb_kneel==1,weights=x.w) if len(x)>4 else 0 for x in (k2[(k2.down==dn)&k2.half_seconds_remaining.between(a+(a>0),b)&((k2.score_differential>8)==big)] for a,b in zip(ed,ed[1:]))],2) for big in (False,True) for dn in (1,2,3,4)]
k1=KN[(KN.half==1)&(KN.half_seconds_remaining<=60)]; O['kn1']=[r([np.average(x.qb_kneel==1,weights=x.w) if len(x)>4 else 0 for x in (k1[k1.half_seconds_remaining.between(a+(a>0),b)&k1.yardline_100.between(c,e)] for a,b in ((0,10),(10,20),(20,30),(30,45),(45,60)))],2) for c,e in ((71,99),(51,70),(1,50))]
# ---- clock: seconds from this snap to the next
x=D[(D.qtr<=4)&((D.play_type.isin(['pass','run','qb_kneel','qb_spike','punt','field_goal','kickoff'])&(D.down.notna()|(D.kickoff_attempt==1)))|(D.fl&D.down.notna())|(D.extra_point_attempt==1)|(D.two_point_attempt==1))].copy(); g=x.groupby(['game_id','half'],sort=False); x['dt']=x.half_seconds_remaining-g.half_seconds_remaining.shift(-1); x['np']=g.posteam.shift(-1); x=x[x.season>=T-7]
def cc(d): s=d.half_seconds_remaining; h=d.half; e=d.score_differential; return np.select([(h==1)&(s<=120),h==1,(s<=120)&(e<=0),s<=120,(s<=300)&(e<=0),s<=300,(s<=900)&(e<=-9),(s<=900)&(e>=9)],[1,0,4,5,2,3,6,7],0)
S=x[(x.np==x.posteam)&(x.penalty!=1)&x.play_type.isin(['pass','run'])&(x.touchdown!=1)&x.dt.between(1,50)].copy(); S['c']=cc(S); rs=np.select([S.incomplete_pass==1,S.sack==1,S.out_of_bounds==1,S.complete_pass==1],[0,4,2,1],3); q9=np.linspace(0,1,9)
O['clk']=[[r(bins(S.dt[(S.c==c)&(rs==k)],S.w[(S.c==c)&(rs==k)],10),0) for k in range(5)] for c in range(8)]
O['ob']=r([np.average(CP.out_of_bounds==1,weights=CP.w),np.average(RU.out_of_bounds==1,weights=RU.w)])
def m(z): return round(float(np.average(z.dt,weights=z.w)),1)
c=x[(x.np!=x.posteam)&x.dt.between(0,40)]; O['ct']=dict(punt=m(c[c.play_type=='punt']),fg=m(x[(x.play_type=='field_goal')&x.dt.between(0,20)]),to=m(c[c.play_type.isin(['pass','run'])]),td=m(x[x.play_type.isin(['pass','run'])&(x.touchdown==1)&x.dt.between(0,30)]),kick=m(x[(x.play_type=='kickoff')&(x.season>=T-1)&x.dt.between(0,20)]),kneel=m(x[(x.play_type=='qb_kneel')&(x.np==x.posteam)&x.dt.between(1,50)]),nop=m(x[(x.play_type=='no_play')&(x.np==x.posteam)&x.dt.between(0,45)]))
O['obsec']=0
# ---- two-point tries and onside kicks
Tp=D[(D.extra_point_attempt==1)|(D.two_point_attempt==1)].copy(); Tp['two']=(Tp.two_point_attempt==1); t4=Tp[(Tp.qtr==4)]; O['two']=dict(base=round(float(np.average(Tp[Tp.qtr<4].two,weights=Tp[Tp.qtr<4].w)),3),q4={str(int(k)):round(float(np.average(v.two,weights=v.w)),2) for k,v in t4.groupby('score_differential') if len(v)>=25 and -20<=k<=20},p=.48)
# ---- penalties: accepted, by group, per snap; which wipe out the play; yards; automatic first downs
sn=sc[sc.play_type.isin(['pass','run','no_play'])&(sc.qb_kneel!=1)&(sc.qb_spike!=1)]; sn=sn[sn.season>=T-7]
dc=np.select([sn.down==1,sn.down==2,(sn.down==3)&(sn.ydstogo<=3),sn.down==3],range(4),4); live=sn.play_type.isin(['pass','run']); pt=sn.penalty_type.fillna('').astype(str); grp=np.where((sn.pg=='Dcov')&(pt=='Defensive Pass Interference'),'DPI',sn.pg.astype(str)); O['pen']={}
dsh=[np.average(P.qb_dropback[m]==1,weights=P.w[m]) for m in (P.down==1,P.down==2,(P.down==3)&(P.ydstogo<=3),(P.down==3)&(P.ydstogo>3),P.down==4)]
al4=D[(D.down==4)&(D.season>=T-7)]; n4=al4.w[al4.play_type.isin(['pass','run','no_play','punt','field_goal'])].sum()
for k in ['Opre','Ohold','Ooth','Dpre','DPI','Dcov','Drough']:
    h=grp==k; e=sn[h]; O['pen'][k]=dict(r=r([np.average(h[dc==j],weights=sn.w[dc==j]) for j in range(5)],5),n=round(float(np.average(e.play_type=='no_play',weights=e.w)),3),y=r(bins(e.pyd,e.w),1))
ST=D[D.pg.eq('ST')&(D.season>=T-2)]; ns=D[(D.season>=T-2)]; nk=(ns.w*((ns.punt_attempt==1)|(ns.kickoff_attempt==1))).sum(); O['pen']['ST']=dict(r=round(float(ST.w.sum()/nk/2),5),y=r(bins(ST.pyd,ST.w),1))
# what a run/pass call does to the live-ball fouls (play text keeps the call on wiped-out snaps)
h1=sn[(sn.home_team==sn.posteam)]; O['phome']={k:round(float(np.log((np.average(grp[(sn.home_team==sn.posteam).values]==k,weights=h1.w)+1e-9)/(np.average(grp[(sn.home_team!=sn.posteam).values]==k,weights=sn.w[(sn.home_team!=sn.posteam).values])+1e-9))/2),3) for k in ['Opre','Ohold','Ooth','Dpre','DPI','Dcov','Drough']}
for k,v in O['pen'].items():
    if k in('Opre','Dpre'): v['r'][4]=round(float(sn.w[(grp==k)&(sn.down==4).values].sum()/n4),5)
    elif k!='ST': v['r'][4]=v['r'][2]
    if k in('DPI','Dcov'): v['r']=[round(a/b,5) for a,b in zip(v['r'],dsh)]
O['rates']={k:round(float(v),5) for k,v in O['rates'].items()}; ES=D[(D.two_point_attempt!=1)&D.play_type.isin(['pass','run','qb_kneel','qb_spike'])&(D.season>=T-7)]; ea=ES[(ES.pass_attempt==1)&(ES.sack!=1)]; er=ES[(ES.rush_attempt==1)|(ES.qb_kneel==1)]; es=ES[ES.sack==1].w.sum(); pl=ea.w.sum()+es+er.w.sum(); ec=ea[ea.complete_pass==1]
O['rates'].update({k:round(float(v),5) for k,v in dict(passE=(ea.w.sum()+es)/pl,cmpE=ec.w.sum()/ea.w.sum(),intE=ea.w[ea.interception==1].sum()/ea.w.sum(),sackE=es/(ea.w.sum()+es),yc=np.average(ec.passing_yards.fillna(0),weights=ec.w),yr=np.average(er.rushing_yards.fillna(0),weights=er.w),fl=D.w[(D.season>=T-7)&(D.fumble_lost==1)].sum()/pl).items()})
pz=D[(D.season>=T-3)&(D.punt_attempt==1)&D.yardline_100.notna()&(D.touchdown!=1)]; nz=nxt(pz); O['rates']['netP']=round(float(np.average(nz.yardline_100-(100-nz.fy),weights=nz.w)),2)

def short_():
    n=d_=0.
    for x,key,k0 in ((RU[RU.yardline_100>20],'ry',9),(CP[CP.yardline_100>20],'cy',19)):
        x=x[x.down.isin([2,3])&x.ydstogo.between(2,6)]; g=dgrp(x); lo=O[key]['lo']
        for i in range(10):
            for t in range(2,7):
                q=x[(g==i)&(x.ydstogo==t).values]; q=q[q.yards_gained<=k0]
                if len(q)<40: continue
                F=np.r_[0,O[key]['t'][i]]; f=lambda k: F[k-lo+1]-F[k-lo]; w=q.w.sum(); real=q.w[q.yards_gained==t-1].sum(); n+=real-w*f(t-1); d_+=w*(f(t)+f(t+1)+f(t+2))
    return round(float(max(0,n/d_)),3)
O['short']=short_(); print('short',O['short'])
O['save']=.95; O['resp']=dict(d=[.06,.10,.11,0,-.075,-.08,-.055],q=[.5,1.])
O['through']=T
FT=pd.concat(TG); FT=FT[(FT.stype=='REG')&(FT.season<=T)].reset_index(drop=True)
def est(num,den,key,carry,k):
    lg=FT.groupby('season')[[num,den]].sum(); lg=lg[num]/lg[den]; q=pd.DataFrame({'k':FT[key],'s':FT.season,'w':FT.week,'n':FT[num].astype(float),'e':FT[den]*FT.season.map(lg)}).sort_values(['k','s','w']); g=q.groupby(['k','s']); n=g.n.cumsum()-q.n; e=g.e.cumsum()-q.e; p=g[['n','e']].sum(); pv=p.reindex([(a,b-1) for a,b in zip(q.k,q.s)]).fillna(0).values
    return ((n+carry*pv[:,0]+k)/(e+carry*pv[:,1]+k)).reindex(FT.index)
FT['cov']=FT.Dcov; O['team']={}
for nm_,num,den,k in (('Opre','Opre','snap',15),('Ohold','Ohold','snap',15),('Ooth','Ooth','snap',15),('Dpre','Dpre','snap',15),('cov','Dcov','snap',15),('Drough','Drough','snap',15),('ST','ST','snap',15),('xc','x20','cp',25),('xr','x10','des',25),('scr','scr','db',15),('tm','tm','tn',150)):
    lg=FT.groupby('season')[[num,den]].sum(); base=FT[den]*FT.season.map(lg[num]/lg[den]); m=(FT.season>=max(2012,T-10))&(base>0); w=(base*.5**((T-FT.season)/4))[m].values; y=(FT[num]/base.replace(0,np.nan))[m].values; X=np.c_[np.ones(m.sum()),np.log(est(num,den,'posteam',.4,k))[m],np.log(est(num,den,'defteam',.4,k))[m]]; I=np.linalg.inv((X*w[:,None]).T@X); c=I@((X*w[:,None]).T@y); s2=(w*(y-X@c)**2).sum()/m.sum()*1.; t=c/np.sqrt(np.diag(I)*(w*w*(y-X@c)**2).mean()/(w.mean()) if 0 else np.diag(I)*((w*(y-X@c)**2).sum()/(len(w)-3)))
    wl=.5**((T-FT.season)/HL)*((FT.season>=T-7)|(nm_ in('xc','xr','scr'))); lgv=(wl*FT[num]).sum()/(wl*FT[den]).sum(); O['team'][nm_]=[k,round(float(c[1]),2) if t[1]>1.5 else 0,round(float(c[2]),2) if t[2]>1.5 else 0,round(float(lgv),5)]; print(nm_,c[1:].round(2),t[1:].round(1))
TS=FT[FT.season>=T-12].groupby(['season','posteam'])[['x20','cp','cy','x10','des']].sum(); 
def el(a,b): a,b=np.log(a),np.log(b); a-=a.groupby('season').transform('mean'); b-=b.groupby('season').transform('mean'); return round(float((a*b).sum()/(b*b).sum()),2)
O['el']=dict(c=el(TS.x20/TS.cp,TS.cy/TS.cp)); RD=RU[RU.season>=T-12].assign(x=lambda q:(q.yards_gained>=10)*1.).groupby(['season','posteam']).agg(x=('x','mean'),y=('yards_gained','mean')); O['el']['r']=el(RD.x,RD.y); print(O['el'])
json.dump(O,open(sys.argv[2],'w'),separators=(',',':')); print(T,len(json.dumps(O,separators=(',',':'))),'bytes'); print({k:O[k] for k in ['rates','team','x0','cgoal','rgoal','sgoal','fum','fg','fgp','efg','ob','ct','kick','phome','cx','rx','cx_m','rx_m']}); print({k:(v['r'],v.get('n'),v['y']) for k,v in O['pen'].items()}); print(O['ons'],O['rates']); print({k:O[k] for k in('two','kn2','kn1','punt','intr','fumr')})
