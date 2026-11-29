"""成员B：将旧版SQLite升级到新文件；保留A数据与C阵容，拒绝静默覆盖本地业务改动。"""
import sqlite3,sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
if len(sys.argv)!=3:raise SystemExit('用法 python bin/upgrade_sqlite.py 旧库路径 新库路径')
source=Path(sys.argv[1]).resolve();target=Path(sys.argv[2]).resolve()
if not source.is_file() or target.exists() or source==target:raise SystemExit('旧库必须存在，新库路径必须尚不存在；不会覆盖原数据库。')
old=sqlite3.connect('file:'+source.as_posix()+'?mode=ro',uri=True);old.row_factory=sqlite3.Row
baseline=sqlite3.connect(':memory:');baseline.row_factory=sqlite3.Row
baseline.executescript((ROOT/'data/demo/schema.sql').read_text(encoding='utf8'));baseline.executescript((ROOT/'data/seed.sql').read_text(encoding='utf8'))
conflicts=[]
for table in ['competitions','tournament_groups','matches','teams','players','squads','match_team_stats','match_events','standings']:
 fields=[x['name'] for x in baseline.execute('PRAGMA table_info('+table+')')];pk=[x['name'] for x in baseline.execute('PRAGMA table_info('+table+')') if x['pk']]
 expected={tuple(row[k] for k in pk):dict(row) for row in baseline.execute('SELECT * FROM '+table)}
 for row in old.execute('SELECT * FROM '+table):
  value={k:row[k] for k in fields};key=tuple(row[k] for k in pk)
  if expected.get(key)!=value:conflicts.append({'table':table,'key':key,'reason':'本地新增或修改，需先人工合并以防ID冲突'})
 # Deleted baseline rows are also a local change.
 keys={tuple(row[k] for k in pk) for row in old.execute('SELECT * FROM '+table)}
 for key in expected.keys()-keys:conflicts.append({'table':table,'key':key,'reason':'本地删除记录，需人工确认'})
if conflicts:
 report=target.with_suffix('.conflicts.json');report.write_text(json.dumps(conflicts,ensure_ascii=False,indent=2),encoding='utf8');raise SystemExit('检测到本地业务变更，未创建新库。差异清单：'+str(report))
target.parent.mkdir(parents=True,exist_ok=True);new=sqlite3.connect(target);new.row_factory=sqlite3.Row
try:
 new.executescript('BEGIN;'+(ROOT/'data/history/schema.sql').read_text(encoding='utf8')+(ROOT/'data/history/seed.sql').read_text(encoding='utf8')+'COMMIT;')
 # Existing A accounts, interactions and real favorite foreign keys remain valid.
 tables=['users','team_profiles','team_members','messages','assignments','favorite_matches','favorite_teams','lineups','lineup_players']
 new.execute('PRAGMA foreign_keys=OFF');new.execute('BEGIN')
 for table in reversed(tables):new.execute('DELETE FROM '+table)
 for table in tables:
  for row in old.execute('SELECT * FROM '+table):
   cols=row.keys();new.execute('INSERT INTO '+table+' ('+','.join(cols)+') VALUES ('+','.join('?' for _ in cols)+')',list(row))
 for title,key in [('设计文档','design'),('部署文档','deployment'),('历届数据说明','history')]:
  if not new.execute('SELECT 1 FROM assignments WHERE file_key=?',(key,)).fetchone():new.execute('INSERT INTO assignments(member_id,title,file_key) VALUES(NULL,?,?)',(title,key))
 bad=new.execute('PRAGMA foreign_key_check').fetchall()
 if bad:raise ValueError('迁移外键检查失败：'+str(bad))
 new.commit();new.execute('PRAGMA foreign_keys=ON');print('升级成功，新库：'+str(target)+'；原库未改动。请备份后切换DB_DSN。')
except Exception:
 if new.in_transaction:new.rollback()
 raise
finally:new.close();old.close();baseline.close()
