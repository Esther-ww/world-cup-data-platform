"""A 对 B 集成版的交叉验收，同时核对提交材料下载。

python tests/a_acceptance.py /path/to/php.exe
运行数据保留在 .test-runs/，结果写入 data/team/A验B测试结果.json。
"""
import hashlib
from datetime import date as current_date
import http.cookiejar
import json
import os
from pathlib import Path
import re
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

ROOT = Path(__file__).resolve().parents[1]
PHP = sys.argv[1] if len(sys.argv) > 1 else "php"
CHECKS = []


def check(name, condition, details=""):
    if not condition:
        raise AssertionError(name)
    CHECKS.append({"name": name, "result": "PASS", "details": details})


def client():
    return urllib.request.build_opener(
        urllib.request.ProxyHandler({}),
        urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()),
    )


def main():
    runtime = ROOT / ".test-runs" / ("a-" + uuid.uuid4().hex)
    runtime.mkdir(parents=True)
    db = runtime / "acceptance.sqlite"
    env = {**os.environ, "DB_DSN": "sqlite:" + str(db)}
    installed = subprocess.run([PHP, "bin/setup.php", "demo"], cwd=ROOT,
                               env=env, capture_output=True, text=True, encoding="utf-8")
    check("全新集成库安装", installed.returncode == 0, installed.stdout.strip())
    conn = sqlite3.connect(db)
    conn.row_factory = sqlite3.Row
    initial_count = conn.execute('SELECT COUNT(*) FROM assignments').fetchone()[0]
    materials = json.loads((ROOT / 'data/team/submission-materials.json').read_text(encoding='utf-8'))
    check('新库包含全部提交材料', all(conn.execute('SELECT id FROM assignments WHERE file_key=?', (item['file_key'],)).fetchone() for item in materials))
    # 模拟已安装的旧资料目录，再用CLI补齐，不能依赖重建业务库。
    for item in materials:
        conn.execute('DELETE FROM assignments WHERE file_key=?', (item['file_key'],))
    conn.commit()
    for attempt in range(2):
        published = subprocess.run([PHP, 'bin/publish_submission.php'], cwd=ROOT,
                                   env=env, capture_output=True, text=True, encoding='utf-8')
        check('发布材料成功：第' + str(attempt + 1) + '次', published.returncode == 0, published.stdout.strip())
    check('重复发布不增加重复记录', conn.execute('SELECT COUNT(*) FROM assignments').fetchone()[0] == initial_count)
    check('发布不重建比赛业务数据', conn.execute('SELECT COUNT(*) FROM matches').fetchone()[0] == 1068)
    file_map = json.loads(subprocess.check_output(
        [PHP, '-r', "echo json_encode(require 'src/files.php');"], cwd=ROOT, text=True, encoding='utf-8'))
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    base = f"http://127.0.0.1:{port}/"
    log = (runtime / "server.log").open("w", encoding="utf-8")
    server = subprocess.Popen([PHP, "-d", "session.save_path=" + str(runtime),
                               "-S", f"127.0.0.1:{port}", "-t", "public"],
                              cwd=ROOT, env=env, stdout=log, stderr=log)

    def request(who, query="", data=None, status=200, binary=False):
        payload = None if data is None else urllib.parse.urlencode(data).encode()
        try:
            response = who.open(base + query, payload, timeout=20)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            body = response.read()
            if response.status != status:
                raise AssertionError(f"{query}: HTTP {response.status}, expected {status}")
            return body if binary else body.decode("utf-8")

    def token(who):
        return re.search(r'name="csrf" value="([^"]+)"', request(who, "?p=auth"))[1]

    try:
        guest, fan, other = client(), client(), client()
        for attempt in range(60):
            try:
                request(guest)
                break
            except OSError:
                time.sleep(0.1)
        sample = conn.execute("SELECT * FROM matches WHERE id=1").fetchone()
        date = sample["kickoff_utc"][:10]
        query = "?" + urllib.parse.urlencode({"p": "matches", "competition": 1,
                    "date": date, "stage": sample["stage"], "team": sample["home_team_id"]})
        page = request(guest, query)
        expected = [r[0] for r in conn.execute(
            "SELECT id FROM matches WHERE competition_id=1 AND date(kickoff_utc)=? "
            "AND stage=? AND (home_team_id=? OR away_team_id=?) ORDER BY kickoff_utc,id",
            (date, sample["stage"], sample["home_team_id"], sample["home_team_id"]))]
        found = list(dict.fromkeys(int(x) for x in re.findall(r'\?p=match&id=(\d+)', page)))
        check("届次、UTC日期、阶段、球队组合筛选", found == expected[:10], query)
        check("筛选计数一致", f"共 {len(expected)} 场" in page)
        check("无结果提示", "没有符合条件的比赛" in request(guest, "?p=matches&competition=1&date=2014-01-01"))
        request(guest, "?p=matches&date=2026-02-31", status=422)
        check("非法日期拒绝", True)
        detail = request(guest, "?p=match&id=1")
        home = conn.execute("SELECT name FROM teams WHERE id=?", (sample["home_team_id"],)).fetchone()[0]
        away = conn.execute("SELECT name FROM teams WHERE id=?", (sample["away_team_id"],)).fetchone()[0]
        check("详情双方及比分一致", home in detail and away in detail and
              f'{sample["home_score"]} : {sample["away_score"]}' in detail)
        check("比赛关联同场阵容", '?p=lineup&match=1' in detail and 'pitch-player' in request(guest, '?p=lineup&match=1'))
        check("详情事件关联同届球员", bool(re.search(r'\?p=player&id=\d+&amp;competition=1', detail)))
        final = conn.execute("SELECT id FROM matches WHERE competition_id=2022 AND stage='final'").fetchone()[0]
        final_page = request(guest, f"?p=match&id={final}")
        check("2022决赛点球与比赛比分分开", "3 : 3" in final_page and "点球大战" in final_page and "4 : 2" in final_page)
        early = conn.execute("SELECT id FROM matches WHERE competition_id=1930 LIMIT 1").fetchone()[0]
        check("早期统计缺失提示", "暂无统计数据" in request(guest, f"?p=match&id={early}"))
        check("无小组赛届次提示", "未设置小组赛" in request(guest, '?p=standings&competition=1934'))

        # 单独创建未开赛边界用例，保留所有来源比赛原数据。
        conn.execute("INSERT INTO matches(id,competition_id,stage,kickoff_utc,match_date,home_team_id,away_team_id,status,venue) "
                     "VALUES(9900001,1,'test','2014-12-01 12:00:00','2014-12-01',?,?,'scheduled','验收临时样例')",
                     (sample["home_team_id"], sample["away_team_id"]))
        conn.commit()
        scheduled = request(guest, '?p=match&id=9900001')
        check("临时未开赛样例显示未开始", "未开始" in scheduled and "0 : 0" not in scheduled,
              "临时测试数据，不计入历史来源数据")
        for who, name in [(fan, 'a_review_fan'), (other, 'a_review_other')]:
            request(who, '?p=auth', {'action':'register', 'csrf':token(who),
                                     'username':name, 'password':'review-local-only-123'})
        for _ in range(2):
            request(fan, '?p=catalog', {'action':'favorite','csrf':token(fan),'type':'match','id':1,'save':1})
        uid = conn.execute("SELECT id FROM users WHERE username='a_review_fan'").fetchone()[0]
        check("收藏真实比赛且去重", conn.execute("SELECT COUNT(*) FROM favorite_matches WHERE user_id=? AND match_id=1", (uid,)).fetchone()[0] == 1)
        profile = request(fan, '?p=profile')
        check("个人中心返回同一比赛详情", '?p=match&amp;id=1' in profile and home in profile and away in profile)
        check("不同用户收藏隔离", '?p=match&amp;id=1' not in request(other, '?p=profile'))
        request(fan, '?p=profile', {'action':'favorite','csrf':token(fan),'type':'match','id':1,'save':0})
        check("取消收藏后刷新移除", '?p=match&amp;id=1' not in request(fan, '?p=profile'))
        request(fan, '?p=b_admin', status=403)
        check("普通用户禁止B后台", True)
        request(fan, '', {'action':'favorite','csrf':'bad','type':'match','id':1,'save':1}, status=403)
        check("收藏CSRF校验", True)
        request(fan, '', {'action':'logout','csrf':token(fan)})
        request(fan, '?p=profile', status=403)
        check("退出后个人中心拒绝", True)

        download_ids = re.findall(r'\?p=file&amp;id=(\d+)', request(guest, '?p=downloads'))
        check("下载页面包含全部发布记录", len(download_ids) == conn.execute('SELECT COUNT(*) FROM assignments').fetchone()[0])
        for row in conn.execute('SELECT id,title,file_key FROM assignments'):
            body = request(guest, '?p=file&id=' + str(row['id']), binary=True)
            original = (ROOT / 'data' / file_map[row['file_key']]).read_bytes()
            check('下载：' + row['title'], len(body) > 0 and body == original,
                  f"key={row['file_key']} bytes={len(body)} sha256={hashlib.sha256(body).hexdigest()}")
        request(guest, '?p=file&id=9999999', status=404)
        check("未知下载404", True)
    finally:
        server.terminate()
        server.wait(timeout=10)
        conn.close()
        log.close()
    report = {"date":current_date.today().isoformat(), "integration_baseline":"fcbb2a2",
              "php":subprocess.check_output([PHP, '-r', 'echo PHP_VERSION;'], text=True),
              "database":"SQLite", "passed":len(CHECKS), "checks":CHECKS}
    (ROOT/'data/team/A验B测试结果.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({"passed":len(CHECKS), "report":"data/team/A验B测试结果.json"}, ensure_ascii=False))


if __name__ == '__main__':
    main()
