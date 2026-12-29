# Civic Ledger US · 公职图谱

**[Open the live site · 在线访问](https://mangooding.github.io/civic-ledger-us/)**　·　[New York City · 纽约市](https://mangooding.github.io/civic-ledger-us/#towns?id=p3651000)　·　[Update runs · 更新记录](https://github.com/mangooding/civic-ledger-us/actions/workflows/pages.yml)

The public site is a single read-only page. GitHub Actions checks sources daily at 01:17 UTC (09:17 UTC+8) and publishes every language together. A failed source retains its prior records. Failed checks stop deployment. The [coverage report](https://github.com/mangooding/civic-ledger-us/blob/pages-data/coverage.json) tracks dates, counts and source alerts for the live edition. The figures under Coverage below describe the offline seed.

在线版由独立的 GitHub Actions 任务采集和发布，不依赖个人电脑。默认北京时间每天 09:17 触发，实际时间取决于队列。所有语言共用同一份数据。核验未通过时保留上次发布的网页。后台及本机修订只在本地运行，以下本机链接需安装后使用。

A local, multilingual directory of U.S. public offices. Explore a municipality, look up its council and mayor, then follow documented office and jurisdiction links to county, state and federal officials. Each connection has a reason and links to its sources.

从市镇、县、州到联邦，按姓名、职务、地名、选区或地理编号查找公职人员。在关系链中点任一人旁的「＋」即可继续展开，选择两个人也可以查看最短路径。点连线查看任职、委员会、表决或辖区依据。支持中英对照、简体中文、英语、西班牙语和法语。

### [Office changes · 人事观察](https://mangooding.github.io/civic-ledger-us/#watch)

The percentages are judgments about the named handover by the end of the scheduled month. A preliminary House list receives 95% and a Senate election listing or published inauguration receives 99%. These tiers are subjective. The opening House rolls provide historical context only. A failed check, conflicting source or reached date removes the estimate. A term end alone never earns a percentage. See [a documented municipal handover](https://mangooding.github.io/civic-ledger-us/#watch?seat=mayor-NE-loup).

百分比表示预计当月内完成该席位交接的可能性。众院预备名单给 95%，参院当选名单或正式就职安排给 99%。这些数值按材料类型主观分级，历史点名记录仅供对照。来源失效、内容冲突或到期后停止估算。仅有任期终止日期时不推断离任。点开百分比可查方法和原始记录。

### [Explore a chain · 展开关系链](https://mangooding.github.io/civic-ledger-us/#network?person=mu-s3907907090-ede05817f9663044)

Use **+** on any person to branch, or select **Show all** for all direct neighbors. The side panel lets you search for a specific connection. Select a line for its evidence. You can expand a path between two people, isolate a branch and share the current view. Repeated ancestors link back to their existing position.

Orange indicates a recorded appointment or vote, multiple shared committees, or confirmed overlapping service on one council. Teal marks common institutions, official roles or succession. Dashed blue marks geographic, directory and provisional links. These categories describe public records only.

点击「展开全部」查看所选人物的所有直接关联，也可以在侧栏检索、逐层展开、单独查看某条路径，或复制当前分支的链接。橙色代表任命、记名表决、多个共同委员会或同议会明确重叠的任期，青绿色表示同机构任职或职位接续，蓝紫色虚线表示地域、名录或待核关联。颜色无法证明私交或政治立场。

## Quick start · 本机运行

Use Python 3.11+ and a modern browser with `DecompressionStream`. Run these commands in a virtual environment. On Windows, activate it before installing the dependencies or registering the scheduled task.

建议使用 Python 3.11 或更新版本，在虚拟环境中运行。首次启动会从随附的公开数据生成网页和本地数据库，无需云端账号。

```sh
git clone https://github.com/mangooding/civic-ledger-us.git
cd civic-ledger-us
python -m pip install -r requirements.txt
python -X utf8 server.py --open home
```

| Local view · 本机入口 | Link |
| --- | --- |
| Directory · 人物名录 | [Open](http://127.0.0.1:8793/#people) |
| Municipalities · 市镇 | [New York City](http://127.0.0.1:8793/#towns?id=p3651000) |
| Counties · 县级地图 | [Chilton County](http://127.0.0.1:8793/#counties?fips=01021) |
| Relationships · 关系网络 | [Explore](http://127.0.0.1:8793/#network) |
| 3D view · 三维视图 | [Chicago](http://127.0.0.1:8793/#plaza?town=p1714000) |
| Administration · 本机管理 | [Sign in](http://127.0.0.1:8793/admin/) |

The app listens on the loopback interface. The first launch writes a random local administrator password to `var/首次登录.txt`. Use the account `admin`, then change the password in settings. Keep the server local. Keep `var/`, `output/`, `data/current.json`, generated HTML and administration exports private.

初次登录使用本机生成的随机密码，改密后初始密码文件会自动移除。请用自带的本机服务访问，切勿将整个工作目录作为静态站点发布。独立的 `index.html` 可离线浏览，内容包含本机已发布的修订。

## Coverage · 数据范围

The bundled reference snapshot is dated 2026-12-23. It contains 626 federal and state-level profiles, 3,235 counties and equivalents, and 37,363 municipal and local geographic units. The municipal sample includes 24,269 office records in 4,711 places. Additional state-level and aggregated municipal directories are collected locally. Source dates and quality vary.

随附数据用于首次离线启动。其他州级及汇总名录通过本机采集补充。同一名录、任职范围或地域重叠只代表特定公开记录的联系。关系路径无法证明私交。空白席位可能只是缺少资料，会议记录单独列示。无可靠译名时保留原名。

## Updates · 数据更新

```sh
python -X utf8 collector.py --mode preview
python -X utf8 collector.py --mode manual
python -X utf8 collector.py --mode daily
```

Choose one mode per run. **Preview** queues changes for review. **Manual** checks sources now and respects automatic publication settings. **Daily** runs only when due. Large changes require approval in the local admin panel. The first comprehensive local update will typically exceed the review threshold. A source failure preserves that source’s previous records where available.

每次选择一种模式。首次完整采集通常需要在「审核队列」确认。管理后台可查采集记录、隐藏或补录市镇官员、比较名录冲突并回滚版本。不同语言共享同一份发布数据。地理与地名表每 28 天复核，部分来源按七天轮检。

On Windows, run `./daily.ps1 -Install` in PowerShell to register the optional `CivicLedgerUS-Daily` task for the logged-in account. Use `./daily.ps1` to check it or `./daily.ps1 -Remove` to unregister it. Other platforms can invoke daily mode every 15 minutes with their own scheduler. The app defaults to 09:00 UTC+8. Data check dates use U.S. Eastern time.

Windows 用户可在已激活虚拟环境的 PowerShell 中安装本机计划任务。任务每 15 分钟核对一次设置，默认北京时间每天 9 点后采集。电脑需开机、联网且用户已登录。克隆仓库本身不会安装任何任务。

## Checks · 开发验证

Run `python -X utf8 tools/pages.py` to build the static edition from the public seed, or add `--refresh` to collect live data. Both modes ignore local administrator exports. The only Pages artifact is `_site/index.html`. The public build strips local routes, uses an independent public feed cache and restricts scripts to the specific generated bundle. Run `node tools/check_town_paths.cjs --pages` to test the published graph.

Build the local page before running the checks. Node.js 20+ is needed only for the graph tests. The Python suite uses a temporary database and loopback port.

```sh
python -X utf8 tools/build.py
python -X utf8 -m unittest -v test_portal
node tools/check_connections.cjs
node tools/check_counties.cjs
node tools/check_town_paths.cjs
```

## License · 许可

Original application code is available under the [MIT License](LICENSE). Public records, maps, third-party libraries and other assets have separate source and reuse information in [NOTICES.md](NOTICES.md). Independent project. No government endorsement is implied.
