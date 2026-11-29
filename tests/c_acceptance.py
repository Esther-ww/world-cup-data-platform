"""成员 C 模块在 B 历届集成基线（origin/feature/member-b）上的验收。

用法：python tests/c_acceptance.py <php.exe>

与历史样例测试 tests/c_smoke.py 的区别：
  * 数据库使用 B 的 data/history/schema.sql + seed.sql（23 届、1068 场、9521 名球员）；
  * 覆盖 C 的跨届切换、2026 未知位置 UN、后台表单届次保持等集成改动；
  * 测试使用临时 SQLite 库与临时会话目录，不修改 var/demo.sqlite。
"""
import http.cookiejar
import os
import re
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.error as urlerr
import urllib.parse as uparse
import urllib.request as urlreq
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PHP = sys.argv[1] if len(sys.argv) > 1 else "php"
CHECKS = []


def ok(name, value=True):
    assert value, name
    CHECKS.append(name)


def client():
    return urlreq.build_opener(
        urlreq.ProxyHandler({}),
        urlreq.HTTPCookieProcessor(http.cookiejar.CookieJar()),
    )


class Web:
    def __init__(self, base):
        self.base = base

    def req(self, c, page="", data=None, expect=200):
        try:
            r = c.open(self.base + page, None if data is None else uparse.urlencode(data, doseq=True).encode(), timeout=20)
        except urlerr.HTTPError as e:
            r = e
        with r:
            body = r.read().decode()
            assert r.status == expect, (page, data, r.status, expect, body[:300])
            return body

    def csrf(self, c, page="?p=auth"):
        m = re.search(r'name="csrf" value="([^"]+)"', self.req(c, page))
        assert m, "页面缺少 CSRF 令牌"
        return m.group(1)

    def post(self, c, data, expect=200, page=""):
        return self.req(c, page, data, expect)


def cli(args, env):
    return subprocess.run([PHP] + args, cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf8")


def main():
    with tempfile.TemporaryDirectory(dir=ROOT, ignore_cleanup_errors=True) as tmp:
        tmp = Path(tmp)
        db = tmp / "history.sqlite"
        env = {**os.environ, "DB_DSN": "sqlite:" + str(db), "APP_ADMIN_PASSWORD": "accept-test-only-123"}
        r = cli(["bin/setup.php", "demo"], env)
        ok("历史库初始化", r.returncode == 0)
        ok("重复初始化拒绝覆盖", cli(["bin/setup.php", "demo"], env).returncode != 0)
        ok("创建管理员", cli(["bin/setup.php", "admin"], env).returncode == 0)

        # 普通用户（C 不提供注册，直接写入测试账号）。
        pw_hash = subprocess.check_output(
            [PHP, "-r", "echo password_hash('userpass123', PASSWORD_DEFAULT);"], text=True
        ).strip()
        cn = sqlite3.connect(db)
        cn.execute("INSERT INTO users(username, password_hash, role) VALUES(?,?,'user')", ("fan", pw_hash))
        cn.commit()
        cn.close()

        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        base = f"http://127.0.0.1:{port}/"
        log = (tmp / "server.log").open("w", encoding="utf8")
        server = subprocess.Popen(
            [PHP, "-d", "session.save_path=" + str(tmp), "-S", f"127.0.0.1:{port}", "-t", "public"],
            cwd=ROOT, env=env, stdout=log, stderr=log,
        )
        web = Web(base)
        try:
            guest, fan, admin = client(), client(), client()
            for _ in range(60):
                try:
                    web.req(guest)
                    break
                except OSError:
                    time.sleep(0.1)

            # ------------------------------------------------------------------
            # 公共页面：默认 2014、跨届切换、2026 未知值
            # ------------------------------------------------------------------
            teams = web.req(guest, "?p=teams")
            ok("默认届次为 2014", "TEAMS / 2014" in teams and "巴西" in teams)
            ok("2014 球队卡片 32 支", teams.count('class="team-card"') == 32)

            teams26 = web.req(guest, "?p=teams&competition=2026")
            ok("2026 球队卡片 48 支", "TEAMS / 2026" in teams26 and teams26.count('class="team-card"') == 48)
            ok("2026 球队列表不含未参赛球队", "中国" not in teams26)

            team26 = web.req(guest, "?p=team&id=1&competition=2026")
            ok("2026 巴西名单 22 人", "名单 · 共 22 人" in team26)
            ok("2026 未知资料显示未收录", "未收录" in team26)

            players26 = web.req(guest, "?p=players&competition=2026")
            ok("2026 球员总数 1039", "共 1039 名球员" in players26)
            ok("2026 未知位置显示未收录", "未收录" in players26)
            players_un = web.req(guest, "?p=players&competition=2026&position=UN")
            ok("按 UN 位置筛选", "共 1039 名球员" in players_un)

            p8483 = web.req(guest, "?p=player&id=8483&competition=2026")
            ok("未知生日球员详情", "Raul RANGEL" in p8483 and "数据源未收录" in p8483)
            ok("球员不在该届名单的空状态", "未进入当前演示届次" in web.req(guest, "?p=player&id=21&competition=2026"))

            lineup = web.req(guest, "?p=lineup&match=1")
            ok("旧 2014 阵容可读", "4-3-3" in lineup and "pitch-player" in lineup)
            empty = web.req(guest, "?p=lineup&match=11")
            ok("未公布阵容空状态", empty.count("阵容未公布") == 2)

            web.req(guest, "?p=teams&competition=bad", expect=422)
            web.req(guest, "?p=players&competition=9999", expect=422)
            web.req(guest, "?p=team&id=1&competition=-2", expect=422)
            ok("非法届次返回 422")
            web.req(guest, "?p=team&id=99999", expect=404)
            web.req(guest, "?p=player&id=99999", expect=404)
            web.req(guest, "?p=admin", expect=403)
            ok("404 与访客后台拒绝")

            # ------------------------------------------------------------------
            # 权限：普通用户可看公共页，不能进后台或写
            # ------------------------------------------------------------------
            web.post(fan, {"csrf": web.csrf(fan, "?p=auth"), "action": "login",
                           "username": "fan", "password": "userpass123"})
            web.req(fan, "?p=admin", expect=403)
            web.req(fan, "?p=teams")
            ok("普通用户读公共页、拒绝后台")

            # ------------------------------------------------------------------
            # 管理员登录（复用 A 的账号）与 C 后台
            # ------------------------------------------------------------------
            web.post(admin, {"csrf": "wrong-token", "action": "login",
                             "username": "admin", "password": "accept-test-only-123"}, expect=403)
            logged = web.post(admin, {"csrf": web.csrf(admin, "?p=auth"), "action": "login",
                                      "username": "admin", "password": "accept-test-only-123"})
            ok("管理员登录成功", "个人中心" in logged)
            admin_team = web.req(admin, "?p=admin&tab=team")
            ok("管理员进入 C 后台", "管理后台" in admin_team and "球队管理" in admin_team)
            csrf = web.csrf(admin, "?p=admin&tab=team")

            player_admin = web.req(admin, "?p=admin&tab=player&competition=2026")
            ok("后台球员页保持届次 2026", 'name="competition" value="2026"' in player_admin and "9521 人" in player_admin)
            squad_admin = web.req(admin, "?p=admin&tab=squad&competition=2026&team=1")
            ok("后台名单页保持届次 2026", 'name="competition" value="2026"' in squad_admin)
            ok("待添加球员下拉有上限", squad_admin.count("<option") < 400)
            ok("待添加球员可搜索", "Neymar" in web.req(
                admin, "?p=admin&tab=squad&competition=2026&team=1&q=Neymar"))
            lineup_admin = web.req(admin, "?p=admin&tab=lineup&competition=2026")
            ok("后台阵容页保持届次 2026", 'name="competition" value="2026"' in lineup_admin
               and lineup_admin.count("<option") >= 104)

            # UN 球员可编辑，保存后仍是 UN，且重定向保留届次
            edit = web.req(admin, "?p=admin&tab=player&competition=2026&edit=8483")
            ok("UN 球员编辑表单可选择未收录", '<option value="UN" selected>未收录</option>' in edit)
            edit_csrf = re.search(r'name="csrf" value="([^"]+)"', edit).group(1)
            saved = web.req(admin, "?p=admin&tab=player&competition=2026&edit=8483", {
                "csrf": edit_csrf, "action": "playerSave", "id": 8483, "name": "Raul RANGEL",
                "name_en": "Raul RANGEL", "birth_date": "", "nationality": "墨西哥", "position": "UN"})
            ok("UN 球员保存成功", "球员已更新" in saved)
            cn = sqlite3.connect(db)
            ok("UN 位置未被改写", cn.execute("SELECT position FROM players WHERE id=8483").fetchone()[0] == "UN")
            cn.close()

            # ------------------------------------------------------------------
            # 球队 CRUD 与外键保护
            # ------------------------------------------------------------------
            created = web.post(admin, {"csrf": csrf, "action": "teamSave", "id": 0,
                                       "name": "验收队", "name_en": "Accept", "country_code": "ACC"})
            ok("球队创建", "球队已创建" in created and "验收队" in web.req(admin, "?p=admin&tab=team"))
            web.post(admin, {"csrf": csrf, "action": "teamSave", "id": 0,
                             "name": "重复代码", "name_en": "Dup", "country_code": "ACC"}, expect=422)
            web.post(admin, {"csrf": csrf, "action": "teamDelete", "id": 1}, expect=422)
            ok("国家代码唯一与名单外键保护")
            cn = sqlite3.connect(db)
            acc = cn.execute("SELECT id FROM teams WHERE country_code='ACC'").fetchone()[0]
            cn.close()
            web.post(admin, {"csrf": csrf, "action": "teamDelete", "id": acc})
            ok("球队删除", "验收队" not in web.req(admin, "?p=admin&tab=team"))

            # ------------------------------------------------------------------
            # 球员 CRUD
            # ------------------------------------------------------------------
            web.post(admin, {"csrf": csrf, "action": "playerSave", "id": 0, "name": "验收球员甲",
                             "name_en": "Accept A", "birth_date": "", "nationality": "验收",
                             "position": "UN"})
            web.post(admin, {"csrf": csrf, "action": "playerSave", "id": 0, "name": "验收球员乙",
                             "name_en": "Accept B", "birth_date": "2000-01-01", "nationality": "验收",
                             "position": "DF"})
            cn = sqlite3.connect(db)
            pid_a, pid_b = [row[0] for row in cn.execute(
                "SELECT id FROM players WHERE name IN ('验收球员甲','验收球员乙') ORDER BY id")]
            cn.close()
            ok("球员创建（含 UN 与空生日）", pid_a and pid_b)
            ok("新球员出现在后台列表", "验收球员甲" in web.req(
                admin, "?p=admin&tab=player&q=" + uparse.quote("验收球员甲")))
            web.post(admin, {"csrf": csrf, "action": "playerDelete", "id": 21}, expect=422)
            ok("有名单的球员禁止删除")

            # ------------------------------------------------------------------
            # 届次名单：重复号码、重复球员、添加与移出
            # ------------------------------------------------------------------
            web.post(admin, {"csrf": csrf, "action": "squadAdd", "competition_id": 1, "team_id": 1,
                             "player_id": pid_a, "shirt_number": 99})
            web.post(admin, {"csrf": csrf, "action": "squadAdd", "competition_id": 1, "team_id": 1,
                             "player_id": pid_b, "shirt_number": 99}, expect=422)
            web.post(admin, {"csrf": csrf, "action": "squadAdd", "competition_id": 1, "team_id": 2,
                             "player_id": pid_a, "shirt_number": 98}, expect=422)
            ok("同队号码唯一、同届球员唯一")
            ok("名单页显示新球员", "验收球员甲" in web.req(admin, "?p=admin&tab=squad&competition=1&team=1"))
            web.post(admin, {"csrf": csrf, "action": "squadDelete", "competition_id": 1,
                             "team_id": 1, "player_id": pid_a})
            ok("移出名单", "验收球员甲" not in web.req(admin, "?p=admin&tab=squad&competition=1&team=1"))
            web.post(admin, {"csrf": csrf, "action": "playerDelete", "id": pid_a})
            web.post(admin, {"csrf": csrf, "action": "playerDelete", "id": pid_b})

            # ------------------------------------------------------------------
            # 阵容：11 人校验、保存、撤下
            # ------------------------------------------------------------------
            cn = sqlite3.connect(db)
            squad = list(cn.execute(
                "SELECT s.player_id, p.position FROM squads s JOIN players p ON p.id=s.player_id "
                "WHERE s.competition_id=1 AND s.team_id=6 "
                "ORDER BY CASE p.position WHEN 'GK' THEN 1 WHEN 'DF' THEN 2 WHEN 'MF' THEN 3 ELSE 4 END"))
            cn.close()
            gk = [p for p, pos in squad if pos == "GK"][0]
            df = [p for p, pos in squad if pos == "DF"][:4]
            mf = [p for p, pos in squad if pos == "MF"][:4]
            fw = [p for p, pos in squad if pos == "FW"][:2]
            starters = [gk] + df + mf + fw
            fields = {"csrf": csrf, "action": "lineupSave", "match_id": 11, "team_id": 6,
                      "formation": "4-4-2"}
            for pid in starters:
                fields[f"role[{pid}]"] = "starter"
            web.post(admin, fields)
            saved_lineup = web.req(guest, "?p=lineup&match=11")
            ok("阵容保存并前台生效", "4-4-2" in saved_lineup and saved_lineup.count("阵容未公布") == 1)

            bad = {"csrf": csrf, "action": "lineupSave", "match_id": 11, "team_id": 6,
                   "formation": "4-4-2"}
            for pid in starters[:-1]:
                bad[f"role[{pid}]"] = "starter"
            web.post(admin, bad, expect=422)
            ok("少于 11 名首发拒绝", "4-4-2" in web.req(guest, "?p=lineup&match=11"))

            web.post(admin, {"csrf": csrf, "action": "lineupSave", "match_id": 11, "team_id": 1,
                             "formation": "4-4-2"}, expect=422)
            ok("非参赛球队阵容拒绝")

            web.post(admin, {"csrf": csrf, "action": "lineupDelete", "match_id": 11, "team_id": 6})
            ok("撤下阵容", web.req(guest, "?p=lineup&match=11").count("阵容未公布") == 2)

            # 全局 CSRF
            web.post(admin, {"csrf": "wrong-token", "action": "teamSave", "id": 0,
                             "name": "坏令牌", "name_en": "Bad", "country_code": "BAD"}, expect=403)
            ok("写操作 CSRF 保护")

            # ------------------------------------------------------------------
            # CSV 导入：历史 schema 上空库 dry-run 回滚与正式导入
            # ------------------------------------------------------------------
            dry_db = tmp / "dry.sqlite"
            cn = sqlite3.connect(dry_db)
            cn.executescript((ROOT / "data/history/schema.sql").read_text(encoding="utf8"))
            cn.commit()
            cn.close()
            dry_env = {**os.environ, "DB_DSN": "sqlite:" + str(dry_db)}
            r = cli(["bin/import.php", "teams", "--dry-run"], dry_env)
            ok("导入 dry-run 成功", r.returncode == 0, )
            cn = sqlite3.connect(dry_db)
            ok("dry-run 不写入", cn.execute("SELECT COUNT(*) FROM teams").fetchone()[0] == 0)
            cn.close()
            ok("正式导入球队 8 行", cli(["bin/import.php", "teams"], dry_env).returncode == 0)
            cn = sqlite3.connect(dry_db)
            ok("导入结果落库", cn.execute("SELECT COUNT(*) FROM teams").fetchone()[0] == 8)
            cn.close()
            ok("导入球员 184 行", cli(["bin/import.php", "players"], dry_env).returncode == 0)
            cn = sqlite3.connect(dry_db)
            ok("球员导入结果", cn.execute("SELECT COUNT(*) FROM players").fetchone()[0] == 184)
            cn.close()

            # ------------------------------------------------------------------
            # 退出后权限回收
            # ------------------------------------------------------------------
            logout_csrf = web.csrf(admin, "?p=teams")
            web.post(admin, {"csrf": logout_csrf, "action": "logout"})
            web.req(admin, "?p=admin", expect=403)
            ok("退出后后台权限回收")

            print({"passed": len(CHECKS), "checks": CHECKS})
        finally:
            server.terminate()
            server.wait()
            log.close()
            print("TMP", tmp)


if __name__ == "__main__":
    main()
