"""在隔离目录重建来源SQL，核对材料发布和比赛外键；不修改当前业务库。"""
import json,os,shutil,sqlite3,subprocess,sys,uuid
from pathlib import Path
root=Path(__file__).resolve().parents[1]
copy=root/'.test-runs'/('generator-'+uuid.uuid4().hex)
for part in ['data/demo','data/import','data/history/sources']:
 shutil.copytree(root/part,copy/part)
for part in ['bin/build_history.py','data/history/team_names_zh.json','data/team/submission-materials.json']:
 (copy/part).parent.mkdir(parents=True,exist_ok=True)
 shutil.copyfile(root/part,copy/part)
p=subprocess.run([sys.executable,str(copy/'bin/build_history.py')],env={**os.environ,'PYTHONUTF8':'1'},capture_output=True,text=True,encoding='utf-8')
assert p.returncode==0,p.stderr
con=sqlite3.connect(':memory:')
con.executescript((copy/'data/history/schema.sql').read_text(encoding='utf-8'))
con.executescript((copy/'data/history/seed.sql').read_text(encoding='utf-8'))
assert con.execute('SELECT COUNT(*) FROM assignments').fetchone()[0]==14
assert con.execute('SELECT COUNT(*) FROM matches').fetchone()[0]==1068
assert not con.execute('PRAGMA foreign_key_check').fetchall()
for item in json.loads((root/'data/team/submission-materials.json').read_text(encoding='utf-8')):
 assert con.execute('SELECT COUNT(*) FROM assignments WHERE file_key=?',(item['file_key'],)).fetchone()[0]==1
 assert "'"+item['file_key']+"'" in (copy/'data/install.sql').read_text(encoding='utf-8')
print('PASS: snapshot rebuild preserves 14 materials, 1068 matches, valid SQLite FKs; six materials included in MySQL SQL.')
