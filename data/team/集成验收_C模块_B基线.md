# 集成验收记录 · 成员 C 模块（B 历届基线）

- 验收人：成员 C
- 验收基线：`origin/feature/member-b`，提交 `020ccf6`（2026-11-29 12:21:50 +0800）
- 验收分支：`integration/c-on-b`
- 验收日期：2026-11-29
- 环境：Windows 11，PHP 8.1.34（NTS，pdo_sqlite / pdo_mysql / mbstring），Python 3.13.7
- 数据库：`bin/setup.php demo` 生成的 SQLite 临时库（23 届、1068 场、9521 名球员）
- 方式：端到端自动化测试 + 页面实测；测试使用临时库与临时会话目录，不修改 `var/demo.sqlite`

## 1 执行命令与结果

```bash
# 基线
git checkout -b integration/c-on-b origin/feature/member-b

# 成员 C 集成验收（新增，50 项）
python tests/c_acceptance.py "D:/互联网数据库开发/.tools/php/php.exe"

# B 历史版回归（79 项）
python tests/history_smoke.py "D:/互联网数据库开发/.tools/php/php.exe"
```

实际结果：

```text
tests/c_acceptance.py   passed: 50
tests/history_smoke.py  passed: 79
```

## 2 逐项结论

| 检查项 | 步骤/预期 | 实际结果 | 结论 |
|---|---|---|---|
| 默认届次 | 访问 `?p=teams`，默认 2014，32 支参赛球队 | 200，32 张球队卡片 | 通过 |
| 跨届切换 | `?p=teams&competition=2026`，48 支参赛球队，不含未参赛球队 | 200，48 张卡片 | 通过 |
| 球队详情 | 2026 巴西，22 人名单，未知生日显示“未收录” | 200，内容正确 | 通过 |
| 球员检索 | 2026 共 1039 名球员；姓名、球队、位置筛选 | 200，计数与筛选正确 | 通过 |
| 未知位置 | `position=UN` 筛选 1039 人；页面显示“未收录” | 200 | 通过 |
| 球员详情 | 未知生日显示“数据源未收录”；不在该届名单显示空状态 | 200 | 通过 |
| 阵容查看 | 2014 第 1 场显示 4-3-3 与球场图；第 11 场双方“阵容未公布” | 200 | 通过 |
| 非法参数 | 非法/不存在届次返回 422；不存在球队/球员返回 404 | 422 / 404 | 通过 |
| 权限 | 访客与普通用户访问后台 403，可读公共页 | 403 / 200 | 通过 |
| 管理员登录 | 复用 A 的 `users`、会话与 CSRF；错误令牌 403 | 通过 | 通过 |
| 后台届次保持 | 球员/名单/阵容页的筛选与切换保留 `competition` | 隐藏字段均为 2026 | 通过 |
| UN 球员编辑 | 编辑 2026 位置为 UN 的球员，保存后位置不变 | 通过 | 通过 |
| 球队 CRUD | 新建、重复代码 422、有名单球队删除 422、删除新建球队 | 通过 | 通过 |
| 球员 CRUD | 新建（含 UN、空生日）、新球员可在后台列表找到、有名单球员删除 422 | 通过 | 通过 |
| 名单管理 | 同队号码唯一、同届球员唯一；添加与移出 | 通过 | 通过 |
| 阵容管理 | 11 名首发保存并前台生效；少于 11 人 422；非参赛球队 422；撤下恢复空状态 | 通过 | 通过 |
| CSRF | 错误令牌写操作 403 | 403 | 通过 |
| CSV 导入 | 历史 schema 空库 dry-run 回滚；正式导入球队 8 行、球员 184 行 | 通过 | 通过 |
| 退出 | 退出后访问后台 403 | 通过 | 通过 |

## 3 集成中发现并修复的问题

B 的集成版对 C 模块做了届次适配（`LEFT JOIN` 改 `JOIN`、`competition` 参数等）。在验收中发现以下 5 处需要修正：

1. **2026 未知位置球员无法在后台保存**
   - 现象：2026 届 1039 名球员位置为 `UN`，后台编辑表单只有 GK/DF/MF/FW 四个选项；保存 `UN` 返回 422，若直接提交则会被静默改为 GK。
   - 修复：`PlayerController` 保存校验允许 `UN`；`views/admin/player.php` 增加“未收录”选项；公共球员筛选也支持 `UN`。

2. **后台新建球员在列表中不可见**
   - 现象：后台球员列表复用公共查询，`JOIN squads` 只显示当前届次名单内的球员。新建球员尚未进入名单，创建后立即从后台消失，无法继续编辑。
   - 修复：新增 `PlayerModel::adminPlayerSearch()` / `adminPlayerSearchCount()`，后台使用 `LEFT JOIN squads` 列出全部球员，未入当前届名单的显示“未入名单”；公共列表仍按届次过滤。

3. **后台切换球队/比赛/搜索时丢失届次**
   - 现象：名单管理的球队选择、阵容管理的比赛选择、球员管理的搜索表单只提交 `p`、`tab` 等参数，不保留 `competition`。在 2026 届操作后切换一次即回落到 2014。
   - 修复：三个 GET 表单均增加 `competition` 隐藏字段。

4. **非法届次参数静默回退**
   - 现象：`?p=teams&competition=bad` 或 `9999` 返回 200，实际回退到 2014/最新届次，页面标题与参数不一致。
   - 修复：`currentCompetition()` 对非法或不存在届次抛出 `DomainException`，统一返回 422；缺省仍为 2014。

5. **名单待添加球员下拉过大**
   - 现象：2026 届可添加球员 8482 人，后台名单页约 940 KB，一次渲染全部 `<option>`。
   - 修复：`squadAvailablePlayers()` 增加姓名搜索与 200 人上限；名单页增加搜索框并提示缩小范围（页面降至约 50 KB）。

修改文件：

```text
src/PlayerModel.php        currentCompetition / adminPlayerSearch* / squadAvailablePlayers
src/PlayerController.php   位置校验、后台球员查询、名单搜索
src/files.php              C 个人作业下载白名单
views/admin/player.php     位置选项、届次隐藏字段
views/admin/squad.php      届次隐藏字段、待添加球员搜索
views/admin/lineup.php     届次隐藏字段
views/player/index.php     UN 位置筛选
data/history/schema.sql    C 个人作业下载记录
data/install.sql           C 个人作业下载记录
tests/c_acceptance.py      新增 50 项集成验收
README.md                  验收命令与测试说明
```

## 4 对 B 改动（`LEFT JOIN` → `JOIN`）的复核

- 各届 `squads` 均有参赛球队数据，`teams`/`players` 无“完全没有名单”的孤儿记录；按届次 `JOIN squads` 后，23 届球队数与赛程参赛球队数一致。
- 球队列表只显示所选届次参赛球队（例如 2026 为 48 支，不含未参赛球队），符合“按届次查看名单”的页面语义。
- 原 `LEFT JOIN` 会把未参加该届的 58 支历史球队也列入 2014 球队页并显示 0 人，属于错误语义。B 的改动方向正确，保留。
- 后台球员管理需要“球员主数据”视角，不能用同一 `JOIN` 查询；已按第 3 节第 2 条拆分。

## 5 遗留与风险

1. **PHP 版本口径**：README 与部署文档写 PHP 8.2+，本次与既往测试均使用 8.1.34 通过。建议最终文档改为“PHP 8.1+（实测 8.1.34）”或补一次 8.2/8.3 实测。
2. **旧测试 `b_smoke.py` / `c_smoke.py`**：基于 2014 独立演示 schema，与 B 历史版库结构不同，不能直接在本基线运行（`c_smoke.py` 初始化库缺少 `competitions.year`，首页由 B 赛程接管后返回 500；`b_smoke.py` 仍断言 184 名球员）。当前准入门禁为 `history_smoke.py` 与 `c_acceptance.py`。
3. **MySQL 8 安装**：本次验收使用 SQLite；B 已有 MySQL 8 空库安装记录（18 表、27 外键），但成员 C 本轮未在本机重新执行。
4. **个人作业**：已补 `data/personal/C/数据库工程作业.zip`（图书管理系统 PDF + SQL），并在 `src/files.php` 与初始化 SQL 中登记；已在干净部署演练中实际下载验证（A 33,585 字节，C 1,475,677 字节），详见 `data/team/干净部署演练记录.md`。

## 6 结论

成员 C 的球队、球员、届次名单与阵容模块在 B 历届基线上功能完整：公共浏览、跨届切换、2026 未知数据、后台 CRUD、名单唯一性、阵容 11 人校验、CSV 导入、权限与 CSRF 均通过。本轮修复的 5 处问题已回归通过（50 项 C 验收 + 79 项历史回归）。**建议以 `feature/member-b` 为集成基线，合入后完成最终部署演练与提交。**
