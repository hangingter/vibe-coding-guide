# 实验包 · 本地复跑与扩展

[下载实验包](lab-pack.zip)（Python 标准库，Python 3.10+，SQLite 3.35+）。解压进入文件夹。先确认 Python 实际使用的 SQLite 版本，再运行基线测试：

```bash
python3 -c "import sqlite3; print(sqlite3.sqlite_version)"
python3 -m unittest -v
```

## L0 与 L1 · 网页和 API

[分镜单页](../examples/shot-card.html)是第 1 周提供的网页底稿。单页可保存为 index.html，使用 `python3 -m http.server 8000 --bind 127.0.0.1` 在本地验证。第 2 周新增独立 API 与契约测试，参照[第 2 周练习](02-http-contract.html)的失败矩阵。

## L2 · 持久化和租约

job_store.py 用 SQLite 事务兑现重复请求去重、原子领取和过期令牌阻止写入。测试中用两个连接和假时钟重现租约接管。这个基线只模拟本地任务执行，真实供应商调用仍有跨系统的不确定性。扩展任务是增加 attempt 历史、失败和取消状态、供应商回执丢失，并让两个真实 Worker 进程访问同一数据库。交一张故障注入位置与期望持久化结果对照表。

## L3 · 排队、并发和过载

```bash
python3 queue_experiment.py --workers 1 --seed 42 --output workers-1.csv
python3 queue_experiment.py --workers 4 --seed 42 --output workers-4.csv
```

基线使用指数间隔和服务时间，给出逐任务到达、执行和结束时间。更改 Worker 数时复用同一随机种子。测量窗口从虚拟零点到最后一次到达或最后一次完成，取较晚值。加入固定时刻的流量突发后，用相同方法比较两组数据。解释虚拟延迟与真实部署之间的差异，再选一组负载在真实服务中重跑。

## L4 与 L5 · 模型、工具和视频链路

[工具调用示例](../index.html#lesson-4)用固定输入演示调用轨迹。真实作业把硬编码决策替换为模型适配，写跨适配共享的契约测试，并构建你的本地 MCP 查询工具。从假视频供应商开始接入已完成的状态机，再按[第 7 周实验](07-video.html)替换成一项真实服务，保留假环境以便同行复验。

## L6 · 成对评估

```bash
python3 paired_evaluation.py synthetic_scores.csv --seed 42
```

CSV 是虚构教学数据，A/B 每行是同一个 prompt_id。基线计算 B−A 的均值、95% bootstrap 百分位区间和胜平负。合成样本应得到均值 0.5，胜平负 4/2/2。自己添加重复行和缺分的一侧，确认明确报错。实际实验先处理盲评聚合规则，把相关样本按提示词分组，并另外记录未产出视频的尝试、时长和支出。

## 连起来跑 · 独立 API 与 Worker

用两个终端在同一个解压目录运行。两进程通过同一个 SQLite 文件协调。先启动 API，再启动 Worker。第三个终端提交任务。

```bash
python3 local_pipeline.py api --port 8080
python3 local_pipeline.py worker
```

```bash
curl -i http://127.0.0.1:8080/jobs \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: paper-1' \
  -d '{"subject":"雨中的纸船","duration_seconds":5}'
curl -i http://127.0.0.1:8080/jobs/1
```

查询改用实际响应里的 status_url。在 Worker 领取后立刻停止进程。等十秒租约过期，再启动进程并查询同一任务，观察是否完成。用相同键和不同内容重复提交，观察 409。本例只在本机运行，单用户、无生产认证，输出 mock:// 引用。随后按第 2、7、8 周实验补上真实用户、媒体引用、失败状态和供应商验证。
