# 世界杯数据平台

## 首次运行

要求PHP8.2+。SQLite演示开启pdo_sqlite、sqlite3、mbstring；MySQL另需pdo_mysql。无Composer/Node/CDN运行依赖。

```powershell
php bin/setup.php demo
$env:APP_ADMIN_PASSWORD='设置10至72字节密码'
php bin/setup.php admin
Remove-Item Env:APP_ADMIN_PASSWORD
php -d upload_max_filesize=16M -d post_max_size=20M -S 127.0.0.1:8771 -t public
```

打开 http://127.0.0.1:8771/ ，默认显示2026届，顶部可切换全部届次。账号admin，密码自行设置。重复初始化拒绝覆盖。Web根目录仅为public。

## 数据交付

|表|记录|覆盖|
|---|---:|---|
|competitions|23|1930—2026届次、名称、日期、历史胜场积分|
|tournament_groups|137|含第二阶段分组与1950决赛组|
|matches|1068|全部赛程、UTC时间、比分、加时与独立点球比分|
|match_team_stats|1104|1998—2026共552场，双方完整五项统计|
|match_events|10752|来源中的进球、牌、换人、补时及关联球员|
|standings|538|历届小组各阶段来源排名和积分|

同时导入90支历史球队、9521个球员实体、12012条届次名单以维持外键。2026球员身份来自该届源名称，不以同名强行合并旧球员；资料缺口标为未收录。C原20份2014阵容保留，本轮未扩充其他阵容。

1942/1946未举办；1934/1938无小组。1994年前每胜2分，之后3分；积分榜读取来源排名快照。早期统计与牌、换人覆盖不完整，具体见网页“数据覆盖”。1978一场换人源记录无法配对的两条记录未导入，不猜测配对。

## SQL与CSV

- data/install.sql：完整MySQL8结构和历史数据，仅导入空库。
- data/history/schema.sql + seed.sql：SQLite历史库结构与数据。
- data/history/csv/：六张B表UTF-8完整CSV。
- data/history/coverage.json：逐届覆盖；audit.json：一致性审计。
- data/history/sources/、source_manifest.json：来源快照与SHA-256。
- bin/build_history.py：用包内快照重建SQL/CSV（Python标准库）。

MySQL配置DB_DSN、DB_USER、DB_PASS后执行 php bin/setup.php mysql。详细命令见data/team/部署文档.html。

## 已运行旧版的升级

不要把新install.sql导入已有库。旧SQLite可运行：

```text
python bin/upgrade_sqlite.py 旧版数据库绝对路径 新库绝对路径
```

工具不修改原库，保留A账号、团队信息、留言、下载发布、收藏及C阵容。若旧B/C基础数据被本地编辑，输出冲突清单并停止，避免与新历史ID静默冲突。备份后切换DB_DSN到新库。MySQL请用新数据库恢复，保留原库并按部署文档转存账号/交互数据，不能直接覆盖。

## 验收

```text
python tests/history_smoke.py /绝对路径/php.exe
python tests/c_acceptance.py /绝对路径/php.exe
python tests/a_acceptance.py /绝对路径/php.exe
```

2026-11-30在PHP8.3.35/SQLite复测：历史版79项、C集成50项通过。A验B另外检查四条件筛选、比赛详情/阵容关联、收藏去重和隔离、权限、材料发布及下载字节一致性，结果见data/team/A验B测试结果.json。MySQL本轮未重测，B原MySQL8安装和升级证据另行保留。旧tests/b_smoke.py和c_smoke.py为2014样例测试，仅作历史材料；当前版本使用上面三份脚本。

## 页面

?p=matches&competition=2026；?p=matches&competition=（全部）；?p=standings&competition=1930；?p=coverage；?p=b_admin&competition=2026；C球队/球员页支持competition切换。2014的competition_id仍为1，其余届次等于年份。

## 文档及许可

当前六类团队材料：data/team/需求文档.md、设计文档.pdf、实现文档.md、用户手册.md、部署文档.pdf、世界杯数据平台_团队展示.pptx。原C独立说明和PPT保留作历史参考；最终使用集成版实现文档及团队展示稿。data/history/历届数据说明.html记录口径和缺口，来源数据按LICENSE-DATA.txt保留署名与许可。

## 2026-11-30提交整理

A的三份最终个人作业ZIP原样保存在data/personal/2412000，第一份包含报告与插件；完整性及页数见data/team/A个人材料清单.json。网页下载入口为 `?p=downloads`。B个人归档尚未提供；C现有归档保留，其个人作业完整性待确认。

全新安装自动建立14条资料记录。已经安装的库只更新文档/作业目录时，在配置同一DB_DSN的终端运行：

```text
php bin/publish_submission.php
```

脚本先检查文件齐全，在事务中按file_key更新或插入，可重复运行，不重装账号或收藏。新增材料先更新src/files.php及data/team/submission-materials.json，重建SQL会保留清单。团队姓名、队名、组长和正式提交命名等用户确认后补入，详见data/team/提交前检查.txt。

## 中文队名更新

90支国家队均使用中文显示名，西德、东德、苏联、南斯拉夫、扎伊尔等历史实体单独保留。name_en保留英文检索与来源匹配。球队、赛程、积分榜、收藏与事件中的球队名称均来自中文name字段。

已有历史版数据库无需重装，配置同一DB_DSN后执行 `php bin/localize_teams.php`，或执行 `data/history/国家队中文名称更新.sql`。ID、比分、收藏及账号不变。完整映射在team_names_zh.json，90队CSV在data/history/csv/teams.csv。来源原始快照不改写。现有验收PDF截图保留此前版本的真实记录，名称更新以本次SQL和程序为准。
