# Sporty Car Watchlist

本地小型信息筛选系统，用来定期抓取 sgCarMart 上偏运动取向的候选车，并在网页里筛选、可视化、下载结果。

## 当前规则

- MINI: `Cooper S / John Cooper Works / JCW`，约 2.0L，纯汽油，注册年份 2017+，里程优先 100,000 km 以下。
- BMW: 高功率纯汽油版本，包括 `330i`、`340i/M340i`、`430i`、`435i/440i/M440i`、`M135i/M140i`、`M235i/M240i`，注册年份 2017+，里程优先 120,000 km 以下。
- 排除：`330e`、Plug-in Hybrid、Mild Hybrid、Petrol-Electric、330Ci。

## 运行

这是一个 Python 项目。建议使用本地 virtualenv：

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

在这个目录下启动本地服务：

```bash
python -m app.server
```

打开：

```text
http://127.0.0.1:8765
```

页面里可以：

- 一键抓取最新数据
- 打开/关闭本地自动抓取
- 筛选车型、年份、里程、年化价格、车主数
- 查看 3D 年份/里程/价格空间、价格/里程散点图和候选分布
- 全屏查看 3D 空间，并点击球体查看车型详情
- 下载 CSV / JSON

## 数据存储

项目现在使用 SQLite 作为长期存储，文件在：

```text
data/watchlist.sqlite3
```

同时仍会生成便于查看和下载的快照文件：

- `latest.json`
- `latest_shortlist.csv`
- `latest_raw.csv`

SQLite 里有三类核心数据：

- `scrape_runs`：每次抓取任务的时间、数量和筛选条件
- `listings`：每个车源的当前状态，主键是 `listing_key`，优先使用 sgCarMart `id`，没有时使用链接
- `listing_snapshots`：每次抓取时看到的价格、里程、COE、年化价格等历史快照

所以同一辆车不会在当前状态表里重复写入；再次抓到同一个 `listing_key` 时会更新 `listings`，并在 `listing_snapshots` 里追加一条历史记录。

如果你已经有 `data/latest.json`，可以不重新抓网站，直接迁移到 SQLite：

```bash
python scripts/migrate_latest_to_sqlite.py
```

## 命令行抓取

```bash
python scripts/run_scrape.py
```

输出文件会写到 `data/`：

- `latest.json`
- `latest_shortlist.csv`
- `latest_raw.csv`
- `watchlist.sqlite3`

## 数据分析

```bash
python scripts/analyze_price_factors.py
```

这个脚本会基于 `data/latest.json` 输出价格相关性、简化回归、品牌/车型分组均值，以及偏离模型较大的候选车。

## 说明

前端里的自动抓取依赖这个本地服务保持运行；如果电脑关机或服务停止，自动抓取也会暂停。更长期的后台定时可以再接到 Codex automation 或系统定时任务。

## GitHub Pages 静态发布

GitHub Pages 不能运行 Python 抓取服务，所以发布版是只读 dashboard：它读取 `data/latest.json`，可以筛选、看图表、下载 CSV / JSON，但不能在线点击“抓取最新”。

生成静态发布文件：

```bash
python scripts/build_pages.py
```

输出目录是 `site/`。发布到 GitHub Pages 时，把 `site/` 里的内容放到页面路径即可。
