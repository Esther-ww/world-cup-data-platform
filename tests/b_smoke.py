"""成员B：A/B/C集成端到端验收；只使用临时数据库，不修改演示库。"""
import os,sys,re,socket,subprocess,tempfile,time,sqlite3,json,csv,io
import urllib.request as req,urllib.parse as parse,urllib.error as error,http.cookiejar
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; PHP=sys.argv[1] if len(sys.argv)>1 else 'php'; results=[]
def check(name,value=True):
 assert value,name
 results.append(name)
def cli(args,env):return subprocess.run([PHP]+args,cwd=ROOT,env=env,capture_output=True,text=True,encoding='utf8')
def client():return req.build_opener(req.ProxyHandler({}),req.HTTPCookieProcessor(http.cookiejar.CookieJar()))
with tempfile.TemporaryDirectory(dir=ROOT,ignore_cleanup_errors=True) as temp:
 temp=Path(temp);db=temp/'test.sqlite';env={**os.environ,'DB_DSN':'sqlite:'+str(db),'APP_ADMIN_PASSWORD':'local-test-only-123','APP_ADMIN_USER':'admin'}
 r=cli(['bin/setup.php','demo'],env);check('SQLite全新初始化',r.returncode==0)
 check('重复初始化拒绝覆盖',cli(['bin/setup.php','demo'],env).returncode!=0)
 check('创建管理员',cli(['bin/setup.php','admin'],env).returncode==0)
 cn=sqlite3.connect(db)
 check('18张业务表',cn.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table'").fetchone()[0]==18)
 check('C数据184球员保留',cn.execute('SELECT COUNT(*) FROM players').fetchone()[0]==184)
 check('四场双方完整统计',cn.execute('SELECT COUNT(*) FROM match_team_stats').fetchone()[0]==8)
 check('145条事件',cn.execute('SELECT COUNT(*) FROM match_events').fetchone()[0]==145)
 check('无悬空外键',not cn.execute('PRAGMA foreign_key_check').fetchall())
 check('事件球员全部关联',cn.execute('SELECT COUNT(*) FROM match_events WHERE player_id IS NULL').fetchone()[0]==0)
 with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
 url=f'http://127.0.0.1:{port}/'; log=(temp/'server.log').open('w',encoding='utf8')
 server=subprocess.Popen([PHP,'-d','session.save_path='+str(temp),'-S',f'127.0.0.1:{port}','-t','public'],cwd=ROOT,env=env,stdout=log,stderr=log)
 def get(c,p='',data=None,status=200):
  try:r=c.open(url+p,None if data is None else parse.urlencode(data).encode(),timeout=10)
  except error.HTTPError as e:r=e
  with r:
   html=r.read().decode();assert r.status==status,(p,r.status,status,html[:200]);return html
 def token(c,p='?p=auth'):return re.search(r'name="csrf" value="([^"]+)"',get(c,p))[1]
 def post(c,data,status=200,p=''):return get(c,p,data,status)
 try:
  guest,fan,admin=client(),client(),client()
  for _ in range(60):
   try:get(guest);break
   except OSError:time.sleep(.1)
  check('赛程首页与分页','共 12 场' in get(guest) and '第 2 / 2 页' in get(guest,'?p=matches&page=2'))
  check('球队筛选','共 3 场' in get(guest,'?p=matches&team=1'))
  check('日期筛选','共 1 场' in get(guest,'?p=matches&date=2014-06-12'))
  check('阶段筛选','共 6 场' in get(guest,'?p=matches&stage='+parse.quote('小组赛 A')))
  check('无结果空状态','没有符合条件' in get(guest,'?p=matches&date=2099-01-01'))
  get(guest,'?p=matches&team=1abc',status=422);get(guest,'?p=matches&date=2014-02-31',status=422);check('恶意筛选与非法日期拒绝')
  detail=get(guest,'?p=match&id=1');check('详情统计与事件','58' in detail and '乌龙球' in detail and 'Neymar' in detail and 'b-chart' in detail)
  check('无统计空状态','暂无统计数据' in get(guest,'?p=match&id=3'))
  check('积分榜','净胜球' in get(guest,'?p=standings'))
  get(guest,'?p=match&id=99999',status=404);get(guest,'?p=nope',status=404);check('404行为')
  for p in ['?p=b_admin','?p=admin','?p=account_admin']:get(guest,p,status=403)
  post(guest,{'action':'b_delete','table':'matches','id':'1'},403);check('访客后台读写被拒绝')
  for p,text in [('?p=teams','巴西'),('?p=players&q=Neymar','Neymar'),('?p=team&id=1','巴西'),('?p=player&id=21','1992-02-05'),('?p=lineup&match=1','pitch-player'),('?p=lineup&match=11','阵容未公布'),('?p=about','成员分工')]:check('集成 '+p,text in get(guest,p))
  post(fan,{'action':'register','csrf':token(fan),'username':'b_test_fan','password':'fan-test-password'})
  check('A注册与会话可跨模块','b_test_fan' in get(fan,'?p=matches'))
  post(fan,{'action':'favorite','csrf':token(fan),'type':'match','id':1,'save':1});post(fan,{'action':'favorite','csrf':token(fan),'type':'match','id':1,'save':1})
  check('收藏真实比赛且重复不重复写入',cn.execute('SELECT COUNT(*) FROM favorite_matches').fetchone()[0]==1)
  get(fan,'?p=b_admin',status=403);post(fan,{'action':'b_delete','table':'matches','id':1,'csrf':token(fan)},403);check('普通用户越权被拒绝')
  post(admin,{'action':'login','csrf':token(admin),'username':'admin','password':'local-test-only-123'})
  for t in ['competitions','tournament_groups','matches','match_team_stats','match_events','standings']:get(admin,'?p=b_admin&table='+t)
  check('六张表后台可读取')
  post(admin,{'action':'b_delete','table':'matches','id':1,'csrf':'bad'},403);check('CSRF拒绝')
  def save(t,vals,status=200):return post(admin,dict(action='b_save',table=t,csrf=token(admin),**vals),status)
  game=dict(cn.execute('SELECT * FROM matches WHERE id=1').description or []) if False else None
  cn.row_factory=sqlite3.Row
  game=dict(cn.execute('SELECT * FROM matches WHERE id=1').fetchone());game={k:'' if v is None else str(v) for k,v in game.items()}
  save('matches',{**game,'away_team_id':game['home_team_id']},422);check('同队对阵拒绝')
  save('matches',{**game,'away_team_id':'3'},422);check('已有阵容比赛禁止更改球队')
  save('matches',{**game,'home_score':'-1'},422);save('matches',{**game,'kickoff_utc':'2014-02-31 12:00:00'},422);check('负比分与错误日期拒绝')
  save('matches',{**game,'home_score':'4'});check('后台修改后前台同步','4 : 1' in get(guest,'?p=match&id=1'));save('matches',game)
  post(admin,{'action':'b_delete','table':'matches','id':1,'csrf':token(admin)},422);check('关联比赛删除保护')
  game.pop('id');game.update(home_score='',away_score='',status='scheduled',stage='测试计划赛',kickoff_utc='2099-01-01 12:00:00');save('matches',game)
  mid=cn.execute('SELECT MAX(id) FROM matches').fetchone()[0];check('未开赛显示未开始','未开始' in get(guest,f'?p=match&id={mid}'))
  post(admin,{'action':'b_delete','table':'matches','id':mid,'csrf':token(admin)});check('无依赖比赛可删除')
  save('match_team_stats',dict(match_id='3',team_id='8',possession='50',shots='1',shots_on_target='1',corners='1',fouls='1',source_url=''),422);check('非参赛球队统计拒绝')
  save('match_events',dict(match_id='1',team_id='1',player_id='24',event_type='goal',minute='30',stoppage_minute='0',related_player_id='',note='',source_url=''),422);check('跨队球员事件拒绝')
  save('match_events',dict(match_id='1',team_id='1',player_id='21',event_type='yellow',minute='45',stoppage_minute='2',related_player_id='',note='<script>alert(1)</script>',source_url=''))
  check('补时展示和输出转义',"45+2′" in get(guest,'?p=match&id=1') and '&lt;script&gt;' in get(guest,'?p=match&id=1'))
  ev=cn.execute('SELECT MAX(id) FROM match_events').fetchone()[0];post(admin,{'action':'b_delete','table':'match_events','id':ev,'csrf':token(admin)})
  # CSV dry run、重复ID、后续行失败回滚。
  csvfile=temp/'import.csv';csvfile.write_text('id,competition_id,name\n99,1,测试组\n',encoding='utf8')
  r=cli(['bin/b_import.php','tournament_groups',str(csvfile),'--dry-run'],env);check('CSV dry-run无写入',r.returncode==0 and not cn.execute('SELECT id FROM tournament_groups WHERE id=99').fetchone())
  csvfile.write_text('id,competition_id,name\n99,1,测试组\n100,999,错误外键\n',encoding='utf8')
  r=cli(['bin/b_import.php','tournament_groups',str(csvfile)],env);check('CSV后续行失败整批回滚',r.returncode!=0 and not cn.execute('SELECT id FROM tournament_groups WHERE id=99').fetchone())
  csvfile.write_text('id,competition_id,name\n99,1,测试组\n',encoding='utf8');check('合法CSV可导入',cli(['bin/b_import.php','tournament_groups',str(csvfile)],env).returncode==0)
  check('重复CSV拒绝',cli(['bin/b_import.php','tournament_groups',str(csvfile)],env).returncode!=0)
  post(admin,{'action':'b_delete','table':'tournament_groups','id':99,'csrf':token(admin)})
  post(fan,{'action':'logout','csrf':token(fan)});post(fan,{'action':'b_delete','table':'matches','id':1,'csrf':token(fan)},403);check('退出后不可写入')
  get(guest,'?p=file&id=99999',status=404);check('下载不存在文件拒绝')
 finally:
  server.terminate();server.wait(timeout=10);cn.close();log.close()
report=json.dumps({'passed':len(results),'checks':results},ensure_ascii=False,indent=2)
(ROOT/'data/team/B测试结果.json').write_text(report,encoding='utf8')
print(report)
