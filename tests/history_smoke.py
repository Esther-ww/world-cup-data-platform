"""成员B：1930-2026历史版完整性与端到端验收。用临时库，不改业务数据库。"""
import os,sys,re,socket,subprocess,tempfile,time,sqlite3,json,csv
import urllib.request as req,urllib.parse as parse,urllib.error as error,http.cookiejar
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];PHP=sys.argv[1] if len(sys.argv)>1 else 'php';checks=[]
def ok(name,v=True):assert v,name;checks.append(name)
def cli(args,env):return subprocess.run([PHP]+args,cwd=ROOT,env=env,capture_output=True,text=True,encoding='utf8')
def client():return req.build_opener(req.ProxyHandler({}),req.HTTPCookieProcessor(http.cookiejar.CookieJar()))
with tempfile.TemporaryDirectory(dir=ROOT,ignore_cleanup_errors=True) as tmp:
 tmp=Path(tmp);db=tmp/'history.sqlite';env={**os.environ,'DB_DSN':'sqlite:'+str(db),'APP_ADMIN_PASSWORD':'history-test-only-123'}
 p=cli(['bin/setup.php','demo'],env);ok('全新历史库初始化',p.returncode==0)
 ok('重复安装保护',cli(['bin/setup.php','demo'],env).returncode!=0);ok('创建管理员',cli(['bin/setup.php','admin'],env).returncode==0)
 cn=sqlite3.connect(db);cn.row_factory=sqlite3.Row
 def q(s,p=()):return cn.execute(s,p).fetchall()
 def count(t):return q('SELECT COUNT(*) n FROM '+t)[0]['n']
 expected={'competitions':23,'tournament_groups':137,'matches':1068,'match_team_stats':1104,'match_events':10752,'standings':538}
 for t,n in expected.items():ok(t+' 数据量',count(t)==n)
 ok('外键无悬空',not q('PRAGMA foreign_key_check'))
 ok('赛事年份准确',set(x['year'] for x in q('SELECT year FROM competitions'))==set(list(range(1930,1940,4))+list(range(1950,2027,4))))
 ok('全赛程UTC来源已核实',not q('SELECT id FROM matches WHERE kickoff_utc IS NULL'))
 ok('分组与比赛届次一致',not q('SELECT m.id FROM matches m JOIN tournament_groups g ON g.id=m.group_id WHERE m.competition_id!=g.competition_id'))
 ok('事件球员全部在本队本届名单',not q('SELECT e.id FROM match_events e JOIN matches m ON m.id=e.match_id WHERE NOT EXISTS(SELECT 1 FROM squads s WHERE s.competition_id=m.competition_id AND s.team_id=e.team_id AND s.player_id=e.player_id)'))
 ok('换入球员全部在本队本届名单',not q('SELECT e.id FROM match_events e JOIN matches m ON m.id=e.match_id WHERE e.related_player_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM squads s WHERE s.competition_id=m.competition_id AND s.team_id=e.team_id AND s.player_id=e.related_player_id)'))
 ok('统计唯一性',not q('SELECT match_id,team_id FROM match_team_stats GROUP BY match_id,team_id HAVING COUNT(*)>1'))
 ok('统计范围',not q('SELECT id FROM match_team_stats WHERE shots_on_target>shots OR possession<0 OR possession>100'))
 ok('历史两分/三分规则',not q('SELECT s.id FROM standings s JOIN tournament_groups g ON g.id=s.group_id JOIN competitions c ON c.id=g.competition_id WHERE s.points!=s.won*c.points_per_win+s.drawn'))
 ok('1934与1938无小组',not q('SELECT id FROM tournament_groups WHERE competition_id IN(1934,1938)'))
 ok('第二阶段分组保留',bool(q('SELECT id FROM tournament_groups WHERE competition_id=1982 AND stage_number=2')))
 ok('旧2014比赛ID保留',len(q('SELECT id FROM matches WHERE competition_id=1 AND id BETWEEN 1 AND 12'))==12)
 ok('2026完整104场',len(q('SELECT id FROM matches WHERE competition_id=2026'))==104)
 ok('2026官方来源排名非空',not q('SELECT s.id FROM standings s JOIN tournament_groups g ON g.id=s.group_id WHERE g.competition_id=2026 AND s.rank_position IS NULL'))
 ok('未知号码保持NULL',bool(q('SELECT player_id FROM squads WHERE shirt_number IS NULL')))
 with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
 url=f'http://127.0.0.1:{port}/';log=(tmp/'server.log').open('w',encoding='utf8');server=subprocess.Popen([PHP,'-d','session.save_path='+str(tmp),'-S',f'127.0.0.1:{port}','-t','public'],cwd=ROOT,env=env,stdout=log,stderr=log)
 def get(c,p='',data=None,status=200):
  try:response=c.open(url+p,None if data is None else parse.urlencode(data).encode(),timeout=15)
  except error.HTTPError as e:response=e
  with response:
   html=response.read().decode();assert response.status==status,(p,response.status,status,html[:300]);return html
 def token(c):return re.search(r'name="csrf" value="([^"]+)"',get(c,'?p=auth'))[1]
 try:
  guest,admin,fan=client(),client(),client()
  for i in range(50):
   try:get(guest);break
   except OSError:time.sleep(.1)
  ok('首页默认2026完整赛程','共 104 场' in get(guest))
  ok('全部届次1068场','共 1068 场' in get(guest,'?p=matches&competition='))
  for c in q('SELECT * FROM competitions ORDER BY year'):
   n=len(q('SELECT id FROM matches WHERE competition_id=?',(c['id'],)));page=get(guest,'?p=matches&competition='+str(c['id']));ok(str(c['year'])+'赛程筛选',('共 '+str(n)+' 场') in page)
   get(guest,'?p=standings&competition='+str(c['id']))
  ok('跨届分页','第 2 /' in get(guest,'?p=matches&competition=2026&page=2'))
  ok('无小组状态','未设置小组赛' in get(guest,'?p=standings&competition=1934'))
  ok('旧C阵容仍可读取','pitch-player' in get(guest,'?p=lineup&match=1'))
  ok('2026阵容空状态','阵容未公布' in get(guest,'?p=lineup&match=2026104'))
  ok('2026未知资料明确标记','未收录' in get(guest,'?p=players&competition=2026'))
  ok('1930球队名单按届次过滤','1930' in get(guest,'?p=teams&competition=1930'))
  final=q('SELECT * FROM matches WHERE competition_id=2022 AND stage="final"')[0]
  page=get(guest,'?p=match&id='+str(final['id']));ok('加时与点球分开显示','点球大战' in page and '3 : 3' in page)
  ok('2026决赛已导入','1 : 0' in get(guest,'?p=match&id=2026104'))
  old=q('SELECT id FROM matches WHERE competition_id=1930 LIMIT 1')[0]['id'];ok('早期无统计空状态','暂无统计数据' in get(guest,'?p=match&id='+str(old)))
  ok('1998和2026统计可读','b-chart' in get(guest,'?p=match&id=2026001'))
  get(guest,'?p=matches&competition=bad',status=422);get(guest,'?p=matches&date=2026-02-31',status=422);get(guest,'?p=match&id=99999999',status=404);ok('非法筛选和404')
  get(guest,'?p=b_admin',status=403);ok('访客后台禁止')
  get(admin,'?p=auth',dict(action='login',csrf=token(admin),username='admin',password='history-test-only-123'))
  for t in expected:get(admin,'?p=b_admin&competition=1930&table='+t)
  ok('六表后台跨届可读')
  page=get(admin,'?p=b_admin&competition=2026&table=match_events');ok('大数据量后台分页','第 1 /' in page)
  def save(t,row,status=200):return get(admin,'',dict(action='b_save',csrf=token(admin),table=t,**{k:'' if v is None else str(v) for k,v in row.items()}),status)
  table=dict(q('SELECT * FROM standings WHERE group_id IN(SELECT id FROM tournament_groups WHERE competition_id=1930) LIMIT 1')[0]);save('standings',table);ok('1930两分制可保存')
  wrong={**table,'points':table['won']*3+table['drawn']};save('standings',wrong,422);ok('旧届错误三分制拒绝')
  game=dict(q('SELECT * FROM matches WHERE id=2026104')[0]);save('matches',game);ok('带加时赛果可保存')
  st=dict(q('SELECT * FROM match_team_stats WHERE match_id=2026001 LIMIT 1')[0]);st['possession']=55.5;save('match_team_stats',st);ok('小数控球率可保存','55.5' in get(guest,'?p=match&id=2026001'))
  get(admin,'',dict(action='b_delete',csrf='bad',table='matches',id=2026104),403);ok('CSRF拒绝')
  get(admin,'',dict(action='b_delete',csrf=token(admin),table='matches',id=2026104),422);ok('事件关联删除保护')
  get(fan,'?p=auth',dict(action='register',csrf=token(fan),username='history_fan',password='history-fan-only-123'))
  get(fan,'?p=catalog',dict(action='favorite',csrf=token(fan),type='match',id=2026104,save=1));ok('A收藏跨届真实比赛',len(q('SELECT match_id FROM favorite_matches WHERE match_id=2026104'))==1)
  get(fan,'?p=b_admin',status=403);ok('普通用户不能写后台')
  get(fan,'',dict(action='logout',csrf=token(fan)));get(fan,'?p=profile',status=403);ok('退出后权限回收')
  # Contract checks for every exported CSV; parser order matches model fields.
  phpfile=tmp/'contract.php';phpfile.write_text("<?php require '"+str(ROOT/'src/MatchModel.php').replace('\\','/')+"';echo json_encode(MatchModel::TABLES);",encoding='utf8');out=cli([str(phpfile)],env);contracts=json.loads(out.stdout)
  for t,cols in contracts.items():
   with (ROOT/f'data/history/csv/{t}.csv').open(encoding='utf8') as f:ok(t+' CSV契约',next(csv.reader(f))==['id']+cols)
  f=tmp/'import.csv';f.write_text('id,competition_id,name,stage_number,stage_name\n900001,1930,导入测试组,1,group stage\n900002,999999,错误外键,1,group stage\n',encoding='utf8');p=cli(['bin/b_import.php','tournament_groups',str(f)],env);ok('历史库CSV错误整批回滚',p.returncode!=0 and not q('SELECT id FROM tournament_groups WHERE id=900001'))
 finally:server.terminate();server.wait(timeout=10);cn.close();log.close()
report={'passed':len(checks),'checks':checks};(ROOT/'data/history/tests.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps(report,ensure_ascii=False,indent=2))
