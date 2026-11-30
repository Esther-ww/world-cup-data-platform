import csv,json,re,unicodedata,sqlite3,datetime,collections,hashlib,shutil,sys
from pathlib import Path
base=Path(__file__).resolve().parents[1];r=base;src=r/'data/history/sources'
years=list(range(1930,1940,4))+list(range(1950,2027,4));valid={'WC-'+str(y) for y in years}
def load(n):return list(csv.DictReader((src/(n+'.csv')).open(encoding='utf-8-sig')))
def norm(s):return re.sub('[^a-z0-9]','',unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower())
def alias(s,y=None):
 s=norm(s);s={'serbiamontenegro':'serbiaandmontenegro','caboverde':'capeverde','turkiye':'turkey','usa':'unitedstates','unitedstatesofamerica':'unitedstates','bosniaherzegovina':'bosniaandherzegovina','cotedivoire':'ivorycoast','korearepublic':'southkorea','republicofkorea':'southkorea','koreadpr':'northkorea','czechia':'czechrepublic','republicofireland':'republicofireland','ireland':'republicofireland','czechoslovakia':'czechoslovakia','dutchindies':'dutcheastindies','congodr':'drcongo','congodemocraticrepublic':'drcongo'}.get(s,s)
 if y and y<=1990 and s=='germany':s='westgermany'
 return s
def localcsv(n):return list(csv.DictReader((r/f'data/import/{n}.csv').open(encoding='utf-8-sig')))
def val(x):return 'NULL' if x is None else str(x) if isinstance(x,(int,float)) else "'"+str(x).replace("'","''")+"'"
def sql(t,row):return 'INSERT INTO '+t+' ('+','.join(row)+') VALUES ('+','.join(val(v) for v in row.values())+');'
def out(p,text):path=r/p;path.parent.mkdir(parents=True,exist_ok=True);path.write_text(text,encoding='utf8')
# Schema extensions preserve A/C keys while exposing genuine historical values.
schema=(r/'data/demo/schema.sql').read_text(encoding='utf8')
schema=schema.replace('id         INTEGER PRIMARY KEY,\n  name       VARCHAR(100)', 'id         INTEGER PRIMARY KEY,\n  year INTEGER NOT NULL UNIQUE,\n  edition INTEGER NOT NULL,\n  points_per_win INTEGER NOT NULL DEFAULT 3 CHECK(points_per_win IN (2,3)),\n  name       VARCHAR(100)',1)
schema=schema.replace('kickoff_utc    VARCHAR(19) NOT NULL,', "kickoff_utc    VARCHAR(19) NULL,\n  match_date DATE NOT NULL,\n  local_time VARCHAR(5) NULL,\n  time_note VARCHAR(200) NOT NULL DEFAULT '',\n  extra_time INTEGER NOT NULL DEFAULT 0,\n  home_penalties INTEGER NULL,\n  away_penalties INTEGER NULL,\n  source_url VARCHAR(500) NOT NULL DEFAULT '',")
schema=schema.replace('shirt_number   INTEGER NOT NULL CHECK (shirt_number BETWEEN 1 AND 99)','shirt_number   INTEGER NULL CHECK (shirt_number BETWEEN 1 AND 99)')
schema=schema.replace("('GK','DF','MF','FW')","('GK','DF','MF','FW','UN')")
schema=schema.replace('name VARCHAR(20) NOT NULL,UNIQUE(competition_id,name)', "name VARCHAR(80) NOT NULL,stage_number INTEGER NOT NULL DEFAULT 1,stage_name VARCHAR(40) NOT NULL DEFAULT 'group stage',UNIQUE(competition_id,name)")
schema=schema.replace('possession INTEGER NULL','possession REAL NULL').replace('minute BETWEEN 0 AND 120','minute BETWEEN 0 AND 150')
schema=re.sub(r'-- =+[\s\S]*?PRAGMA foreign_keys = ON;', '-- A/B/C集成历史版 SQLite18表；正式MySQL见install.sql。\nPRAGMA foreign_keys = ON;',schema,count=1)
out('data/history/schema.sql',schema)
oldteams=localcsv('teams');oldplayers=localcsv('players');oldsquads=localcsv('squads')
teams=[dict(id=int(x['id']),name=x['name'],name_en=x['name_en'],country_code=x['country_code']) for x in oldteams];tm={};byname={alias(x['name_en']):x['id'] for x in teams}
for t in load('teams'):
 if t['mens_team']!='1':continue
 key=alias(t['team_name']);tid=byname.get(key)
 if not tid:
  tid=max(x['id'] for x in teams)+1;code={'West Germany':'FRG','Germany':'GER','Zaire':'ZAI'}.get(t['team_name'],t['team_code']);teams.append(dict(id=tid,name=t['team_name'],name_en=t['team_name'],country_code=code));byname[key]=tid
 tm[t['team_id']]=tid
for name,code in [('Curaçao','CUW'),('Cape Verde','CPV'),('DR Congo','COD'),('Uzbekistan','UZB'),('Jordan','JOR')]:
 if alias(name) not in byname:
  tid=max(x['id'] for x in teams)+1;teams.append(dict(id=tid,name=name,name_en=name,country_code=code));byname[alias(name)]=tid
# 中文显示名与来源英文标识分离，缺少翻译时拒绝生成以防遗漏。
zh=json.loads((r/'data/history/team_names_zh.json').read_text(encoding='utf8'))
assert all(t['name_en'] in zh for t in teams), '存在未翻译国家队'
for t in teams:t['name']=zh[t['name_en']]
teamnames={x['id']:x['name'] for x in teams}
comps=[];cm={};tournaments={int(x['year']):x for x in load('tournaments') if x['tournament_id'] in valid}
for ed,y in enumerate(years,1):
 cid=1 if y==2014 else y;cm[y]=cid;t=tournaments.get(y,{});comps.append(dict(id=cid,year=y,edition=ed,points_per_win=2 if y<1994 else 3,name=str(y)+' 年男足世界杯',start_date=t.get('start_date','2026-06-11'),end_date=t.get('end_date','2026-07-19')))
groups=[];gm={}
for g in load('groups'):
 if g['tournament_id'] not in valid:continue
 y=int(g['tournament_id'][-4:]);n=g['group_name'].replace('Group ','');stage=int(g['stage_number']);name=n if stage==1 else g['stage_name']+' · '+n
 gid=1 if y==2014 and n=='A' else 2 if y==2014 and n=='B' else 100+len(groups)
 groups.append(dict(id=gid,competition_id=cm[y],name=name,stage_number=stage,stage_name=g['stage_name']));gm[(y,g['stage_name'],g['group_name'])]=gid
for group in json.loads((src/'2026-groups.json').read_text())['groups']:
 gid=100+len(groups);groups.append(dict(id=gid,competition_id=2026,name=group['name'].replace('Group ',''),stage_number=1,stage_name='group stage'));gm[(2026,'group stage',group['name'])]=gid
# Map published source match clocks into UTC only where offset is explicit.
openmatches={};times={}
for y in years:
 data=json.loads((src/f'{y}-full.json').read_text(encoding='utf8'))['matches'];openmatches[y]=data
 for m in data:
  key=(y,m['date'],alias(m['team1'],y),alias(m['team2'],y));times[key]=m
matches=[];mm={};oldkey={}
oldkey={tuple(row['key']):row['id'] for row in json.loads((src/'baseline_match_ids.json').read_text(encoding='utf8'))}
def clock(m):
 text=m.get('time','');match=re.fullmatch(r'(\d{1,2}:\d{2}) UTC([+-]\d+(?::\d{2})?)?',text)
 if not match:return None,m.get('time','')[:5] or None,'仅源当地日期/时间，未确认UTC偏移'
 off=match[2] or '+0';sign=-1 if off.startswith('-') else 1;parts=off[1:].split(':');delta=datetime.timedelta(hours=sign*int(parts[0]),minutes=sign*int(parts[1]) if len(parts)>1 else 0)
 dt=datetime.datetime.fromisoformat(m['date']+'T'+match[1])-delta
 return dt.strftime('%Y-%m-%d %H:%M:%S'),match[1],'源时区 '+text.split(' ',1)[1]
unmatched=[]
for m in load('matches'):
 if m['tournament_id'] not in valid:continue
 y=int(m['tournament_id'][-4:]);key=(y,m['match_date'],alias(m['home_team_name'],y),alias(m['away_team_name'],y));om=times.get(key) or times.get((key[0],key[1],key[3],key[2]))
 if not om:unmatched.append(key)
 utc,local,note=clock(om) if om else (None,m['match_time'],'源当地时间，未确认UTC偏移')
 mid=oldkey.get(key,1000+len(matches));mm[m['match_id']]=mid
 matches.append(dict(id=mid,competition_id=cm[y],group_id=gm.get((y,m['stage_name'],m['group_name'])),stage=m['stage_name'],kickoff_utc=utc,match_date=m['match_date'],local_time=local,time_note=note,home_team_id=tm[m['home_team_id']],away_team_id=tm[m['away_team_id']],home_score=int(m['home_team_score']),away_score=int(m['away_team_score']),status='finished',venue=m['stadium_name']+', '+m['city_name'],extra_time=int(m['extra_time']),home_penalties=int(m['home_team_score_penalties']) if m['penalty_shootout']=='1' else None,away_penalties=int(m['away_team_score_penalties']) if m['penalty_shootout']=='1' else None,source_url='https://github.com/jfjelstul/worldcup/blob/master/data-csv/matches.csv'))
for index,m in enumerate(openmatches[2026],1):
 utc,local,note=clock(m);sc=m['score'];sc={'ft':sc} if isinstance(sc,list) else sc;ft=sc.get('et',sc['ft']);gid=None
 if 'Group ' in m['round']:gid=gm[(2026,'group stage','Group '+m['round'].split('Group ')[1])]
 matches.append(dict(id=2026000+index,competition_id=2026,group_id=gid,stage='group stage' if gid else m['round'],kickoff_utc=utc,match_date=m['date'],local_time=local,time_note=note,home_team_id=byname[alias(m['team1'])],away_team_id=byname[alias(m['team2'])],home_score=ft[0],away_score=ft[1],status='finished',venue=m.get('ground',''),extra_time=int('et' in sc),home_penalties=sc.get('p',[None,None])[0],away_penalties=sc.get('p',[None,None])[1],source_url='https://github.com/openfootball/worldcup.json/blob/master/2026/worldcup-full.json'))
# JF identity IDs, retaining original C players through unambiguous 2014 team/shirt mapping.
players=[dict(id=int(p['id']),name=p['name'],name_en=p['name_en'],birth_date=p['birth_date'] or None,nationality=p['nationality'],position=p['position']) for p in oldplayers];pidmap={};oldshirt={(int(s['team_id']),int(s['shirt_number'])):int(s['player_id']) for s in oldsquads};jsquads=[s for s in load('squads') if s['tournament_id'] in valid]
for s in jsquads:
 if s['tournament_id']=='WC-2014' and (tm[s['team_id']],int(s['shirt_number'])) in oldshirt:pidmap[s['player_id']]=oldshirt[(tm[s['team_id']],int(s['shirt_number']))]
sourceplayers={p['player_id']:p for p in load('players')};squads=[];bad=[]
for s in jsquads:
 sid=s['player_id'];p=sourceplayers[sid];pid=pidmap.get(sid)
 if not pid:
  pid=max(x['id'] for x in players)+1;pidmap[sid]=pid;name=(p['given_name']+' '+p['family_name']).replace('not applicable','').strip();dob=p['birth_date'];dob=dob if re.fullmatch(r'\d{4}-\d{2}-\d{2}',dob) else None;players.append(dict(id=pid,name=name,name_en=name,birth_date=dob,nationality=s['team_name'],position=s['position_code']))
 num=int(s['shirt_number']) or None;squads.append(dict(competition_id=cm[int(s['tournament_id'][-4:])],team_id=tm[s['team_id']],player_id=pid,shirt_number=num))
# 2026 source lacks birth dates and positions: retain null/UN; never invent them.
p26={}
def player26(name,tid):
 key=(tid,norm(name))
 if key not in p26:
  pid=max(x['id'] for x in players)+1;p26[key]=pid;players.append(dict(id=pid,name=name,name_en=name,birth_date=None,nationality=teamnames[tid],position='UN'));squads.append(dict(competition_id=2026,team_id=tid,player_id=pid,shirt_number=None))
 return p26[key]
for m in openmatches[2026]:
 tids=[byname[alias(m['team1'])],byname[alias(m['team2'])]]
 for side,tid in enumerate(tids):
  lu=m.get('lineup',[{},{}])[side]
  for p in lu.get('starter',[])+lu.get('bench',[]):player26(p['name'],tid)
  for s in lu.get('subs',[]):player26(s['on'],tid);player26(s['off'],tid)
  for b in m.get('bookings',[[],[]])[side]:player26(b['name'],tid)
 for side in range(2):
  for g in m.get('goals'+str(side+1),[]):player26(g['name'],tids[1-side] if g.get('owngoal') else tids[side])
events=[]
def event(mid,tid,pid,typ,minute,stop=0,rel=None,note='',source='jf'):
 events.append(dict(id=len(events)+1,match_id=mid,team_id=tid,player_id=pid,event_type=typ,minute=int(minute),stoppage_minute=int(stop),related_player_id=rel,note=note,source_url='https://github.com/jfjelstul/worldcup' if source=='jf' else 'https://github.com/openfootball/worldcup.json/blob/master/2026/worldcup-full.json'))
for g in load('goals'):
 if g['tournament_id'] not in valid:continue
 own=g['own_goal']=='1';event(mm[g['match_id']],tm[g['player_team_id']],pidmap[g['player_id']],'own_goal' if own else 'penalty' if g['penalty']=='1' else 'goal',g['minute_regulation'],g['minute_stoppage'],note='乌龙球受益球队：'+g['team_name'] if own else '')
for b in load('bookings'):
 if b['tournament_id'] not in valid:continue
 event(mm[b['match_id']],tm[b['team_id']],pidmap[b['player_id']],'red' if b['sending_off']=='1' else 'yellow',b['minute_regulation'],b['minute_stoppage'],note='第二张黄牌罚下' if b['second_yellow_card']=='1' else '')
subs=collections.defaultdict(list)
for s in load('substitutions'):
 if s['tournament_id'] in valid:subs[(s['match_id'],s['team_id'],s['minute_regulation'],s['minute_stoppage'])].append(s)
for key,rows in subs.items():
 off=[s for s in rows if s['going_off']=='1'];on=[s for s in rows if s['coming_on']=='1']
 # Preserve source order for paired source rows; retain unmatched substitutions as note instead of guessing.
 if len(off)!=len(on):bad.append(('substitution',key));continue
 for a,b in zip(off,on):event(mm[key[0]],tm[key[1]],pidmap[a['player_id']],'substitution',key[2],key[3],pidmap[b['player_id']])
for index,m in enumerate(openmatches[2026],1):
 mid=2026000+index;tids=[byname[alias(m['team1'])],byname[alias(m['team2'])]]
 def add(tid,name,typ,minute,related=None,note=''):
  ma=re.fullmatch(r'(\d+)(?:\+(\d+))?',str(minute));assert ma,minute
  event(mid,tid,player26(name,tid),typ,ma[1],ma[2] or 0,player26(related,tid) if related else None,note,'open')
 for side in range(2):
  for g in m.get('goals'+str(side+1),[]):
   own=g.get('owngoal');tid=tids[1-side] if own else tids[side];add(tid,g['name'],'own_goal' if own else 'penalty' if g.get('penalty') else 'goal',g['minute'],note='乌龙球受益球队：'+m['team'+str(side+1)] if own else '')
  for b in m.get('bookings',[[],[]])[side]:add(tids[side],b['name'],'red' if 'R' in b['type'] else 'yellow',b['minute'],note='第二张黄牌罚下' if b['type']=='Y/R' else '')
  for s in m.get('lineup',[{},{}])[side].get('subs',[]):add(tids[side],s['off'],'substitution',s['minute'],s['on'])
standings=[]
for s in load('group_standings'):
 if s['tournament_id'] not in valid:continue
 y=int(s['tournament_id'][-4:]);standings.append(dict(id=len(standings)+1,group_id=gm[(y,s['stage_name'],s['group_name'])],team_id=tm[s['team_id']],rank_position=int(s['position']),played=int(s['played']),won=int(s['wins']),drawn=int(s['draws']),lost=int(s['losses']),goals_for=int(s['goals_for']),goals_against=int(s['goals_against']),points=int(s['points']),source_url='https://github.com/jfjelstul/worldcup/blob/master/data-csv/group_standings.csv'))
for group in json.loads((src/'espn-standings-2026.json').read_text())['children']:
 gid=gm[(2026,'group stage',group['name'])]
 for entry in group['standings']['entries']:
  values={x['name']:x.get('value') for x in entry['stats']};tid=byname[alias(entry['team']['displayName'])]
  standings.append(dict(id=len(standings)+1,group_id=gid,team_id=tid,rank_position=int(values['rank']),played=int(values['gamesPlayed']),won=int(values['wins']),drawn=int(values['ties']),lost=int(values['losses']),goals_for=int(values['pointsFor']),goals_against=int(values['pointsAgainst']),points=int(values['points']),source_url='https://www.espn.com/soccer/table/_/league/fifa.world/season/2026'))
# Nullable ranking explicitly denotes computed totals, never an invented official tie-break rank.
schema=schema.replace('rank_position INTEGER NOT NULL CHECK(rank_position>0)','rank_position INTEGER NULL CHECK(rank_position>0)');out('data/history/schema.sql',schema)
# Raw ESPN stats are mapped by both date and team pair; no guessed joins.
matchkey={(m['match_date'],m['home_team_id'],m['away_team_id']):m['id'] for m in matches};stats=[];statkeys=set();statmiss=[]
espn_alias={'United States':'United States','Korea Republic':'South Korea','Korea DPR':'North Korea','Congo DR':'DR Congo'}
for p in sorted((src/'espn').glob('stats-*.json')):
 data=json.loads(p.read_text());ts=data.get('teams',[])
 if len(ts)!=2:continue
 ds=data['date'][:10];compet=data.get('competitors',[]);side={x['homeAway']:x.get('team',{}).get('displayName',x.get('team',{}).get('name','')) for x in compet}
 def etid(name):return byname.get(alias(espn_alias.get(name,name)))
 h=etid(side.get('home',''));a=etid(side.get('away',''));mid=matchkey.get((ds,h,a)) or matchkey.get((ds,a,h))
 if not mid:
  # ESPN dates are UTC; an evening local fixture may fall on the next UTC day.
  candidates=[m for m in matches if m['home_team_id']==h and m['away_team_id']==a and m['kickoff_utc'] and m['kickoff_utc'][:10]==ds]
  mid=candidates[0]['id'] if len(candidates)==1 else None
 if not mid:statmiss.append((p.name,side,ds));continue
 for t in ts:
  tid=etid(t['team'].get('displayName',t['team'].get('name','')));values={x['name']:x['displayValue'] for x in t.get('statistics',[])}
  def num(k):
   text=values.get(k,'').replace('%','');return float(text) if re.fullmatch(r'\d+(?:\.\d+)?',text) else None
  row=dict(id=len(stats)+1,match_id=mid,team_id=tid,possession=num('possessionPct'),shots=num('totalShots'),shots_on_target=num('shotsOnTarget'),corners=num('wonCorners'),fouls=num('foulsCommitted'),source_url='https://www.espn.com/soccer/matchstats/_/gameId/'+str(data['id']))
  if not any(row[k] is not None for k in ['possession','shots','shots_on_target','corners','fouls']) or (mid,tid) in statkeys:continue
  assert tid in [h,a];statkeys.add((mid,tid));stats.append(row)
# Keep known baseline stats if provider snapshot missing.
for row in json.loads((r/'data/import/b_stats.json').read_text()):
 if (row['match_id'],row['team_id']) not in statkeys:row['id']=len(stats)+1;stats.append(row)
for player in players:player['nationality']=zh.get(player['nationality'],player['nationality'])
for ev in events:
 if ev['note'].startswith('乌龙球受益球队：'):
  name=ev['note'].split('：',1)[1];ev['note']='乌龙球受益球队：'+zh.get(name,{alias(en):cn for en,cn in zh.items()}.get(alias(name),name))
alltables={'teams':teams,'players':players,'competitions':comps,'tournament_groups':groups,'matches':matches,'squads':squads}
seed=[]
for t,rows in alltables.items():seed.extend(sql(t,row) for row in rows)
for kind in ['lineups','lineup_players']:
 for row in localcsv(kind):
  row={k:int(v) if k not in ['formation','position'] and v else None if not v else v for k,v in row.items()};seed.append(sql(kind,row))
for t,rows in [('match_team_stats',stats),('match_events',events),('standings',standings)]:seed.extend(sql(t,row) for row in rows);alltables[t]=rows
seed.append("INSERT INTO assignments(member_id,title,file_key) VALUES(NULL,'设计文档','design'),(NULL,'部署文档','deployment'),(2,'B分工完成与验收','b_report');")
seed.append("INSERT INTO assignments(member_id,title,file_key) VALUES(NULL,'历届数据说明','history');")
# Keep the download catalog when rebuilding SQL from the bundled source snapshots.
for item in json.loads((r/'data/team/submission-materials.json').read_text(encoding='utf-8')):
 seed.append(sql('assignments',item))
out('data/history/seed.sql','\n'.join(seed)+'\n')
for t,rows in alltables.items():
 if t not in ['teams','competitions','tournament_groups','matches','match_team_stats','match_events','standings']:continue
 dest=r/f'data/history/csv/{t}.csv';dest.parent.mkdir(parents=True,exist_ok=True)
 with dest.open('w',encoding='utf8',newline='') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
# MySQL schema conversion: explicit table-level foreign keys, dependency order.
blocks={}
for name,body in re.findall(r'CREATE TABLE (\w+)\s*\(([\s\S]*?)\);',schema):
 fks=[]
 def fk(m):fks.append('FOREIGN KEY ('+m[1]+') REFERENCES '+m[3]+'('+m[4]+') ON DELETE '+m[5]);return m[1]+m[2]
 body=re.sub(r'(\w+)(\s+INTEGER(?:\s+(?:NOT NULL|NULL))?)\s+REFERENCES (\w+)\((\w+)\) ON DELETE (CASCADE|RESTRICT)',fk,body);body=re.sub(r'INTEGER PRIMARY KEY','INT UNSIGNED AUTO_INCREMENT PRIMARY KEY',body);body=re.sub(r'\bINTEGER\b','INT UNSIGNED',body);body=body.replace('possession REAL','possession DECIMAL(5,2)')
 if fks:body+=',\n'+',\n'.join(fks)
 blocks[name]='CREATE TABLE '+name+' ('+body+') ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;'
order=['users','competitions','teams','players','tournament_groups','matches','squads','lineups','lineup_players','team_profiles','team_members','messages','assignments','favorite_matches','favorite_teams','match_team_stats','match_events','standings']
initial=re.findall(r'INSERT INTO (?:team_profiles|team_members|assignments)[^;]*;',schema)
views="CREATE VIEW a_team_catalog AS SELECT id,name AS title FROM teams;\nCREATE VIEW a_match_catalog AS SELECT m.id,CONCAT(h.name,' vs ',a.name) AS title FROM matches m JOIN teams h ON h.id=m.home_team_id JOIN teams a ON a.id=m.away_team_id;"
out('data/install.sql','-- 历史版：1930至2026，18表。空MySQL8库安装。\nSET NAMES utf8mb4;\n'+'\n'.join(blocks[n] for n in order)+'\n'+views+'\n'+'\n'.join(initial)+'\n'+'\n'.join(seed)+'\n')
report={'scope':'1930-2026男子世界杯23届','counts':{t:len(rows) for t,rows in alltables.items()},'per_year':{},'unmatched_clocks':unmatched,'unpaired_substitutions':bad,'unmatched_statistics':statmiss}
for y in years:
 ids={m['id'] for m in matches if m['competition_id']==cm[y]};gids={g['id'] for g in groups if g['competition_id']==cm[y]};report['per_year'][y]={'matches':len(ids),'groups':len(gids),'statistics_rows':sum(s['match_id'] in ids for s in stats),'events':sum(e['match_id'] in ids for e in events),'standings':sum(s['group_id'] in gids for s in standings),'utc_times':sum(m['id'] in ids and m['kickoff_utc'] is not None for m in matches)}
out('data/history/coverage.json',json.dumps(report,ensure_ascii=False,indent=2))
print(json.dumps({'counts':report['counts'],'clock_unmatched':len(unmatched),'unpaired_subs':len(bad),'stats_unmatched':len(statmiss)},ensure_ascii=False))
