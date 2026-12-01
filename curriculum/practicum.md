# 实训工程 · 雨巷片场

[下载雨巷片场参考工程](rainlane-practicum.zip) · [打开第 1 周静态分镜工作台](../practicum/web/index.html)

用独立仓库完成同一个视频 Agent 的训练。参考工程的关键链路可以在本地独立复跑。它将用户界面、契约、任务状态、资金动作、生成服务的行为和责任联系起来。每个周次的实训手册说明学员下一步如何把已经观察到的行为升级到真实环境。

## 十分钟建立一次真实 HTTP、队列与媒体证据

要求 Python 3.9+ 和 SQLite 3.35+。解压后在同一项目目录分别打开两个终端：

```bash
python3 -m backend serve --db /tmp/rainlane-practicum.db --port 8081
```

```bash
python3 -m backend worker --db /tmp/rainlane-practicum.db --delay 2 --lease 10
```

打开 `http://127.0.0.1:8081/workbench/`。在工作室 A 确认分镜并生成，观察额度预留和队列状态，播放真实 MP4 数据。媒体是事先制作的固定样片。切换工作室 B，验证 B 不共享 A 的任务与额度。刷新页面，回到已选择的工作室并查询之前的任务。如果网络提交结果未知，工作台保留幂等键供原意图重试。完整 API 手工路线见[第 2 周](02-http-contract.html)。

## 实验入口

| 跟做目标 | 工程入口 | 讲义 |
| --- | --- | --- |
| 独立 GitHub Pages 发布 | web/ | [第 1 周](01-local-to-web.html) |
| HTTP 契约、额度、租户边界 | backend、workbench | [第 2 周](02-http-contract.html) |
| 任务持久化、租约和失效恢复 | backend/store.py | [第 3 周](03-durable-jobs.html) |
| 开环负载与并发实验 | experiments/load_probe.py | [第 4 周](04-load.html) |
| 模型分镜校验和工具授权 | backend/storyboard.py、backend/harness.py、experiments/llm_storyboard.py、experiments/chatbot.py | [第 5 周](05-models.html) · [第 6 周](06-harness.html) |
| 供应商状态适配与媒体边界 | backend/vendor_contract.py，固定媒体样片 | [第 7 周](07-video.html) · [第 8 周](08-isolation.html) |
| 成对评价 | experiments/video_trial.py 与[配对评估实验包](labs.html) | [第 9 周](09-evaluation.html) |
| 回调后幂等入账与经营测算 | backend/payment.py、experiments/unit_economics.py | [第 10 周](10-production.html) |
| ESP32 按键状态机宿主测试 | clients/esp32/ | [第 11 周](11-clients.html) |
| 证据交接与答辩 | 学员仓库 | [第 12 周](12-defense.html) |

## 运行测试与开始独立作业

```bash
python3 -m unittest discover -s tests -v
```

随后按第 3 周在任务执行时终止自己刚启动的 Worker，等租约到期再开第二个进程，并观察同一个任务的第二次领取。退出时按 Ctrl+C 停止各自进程。另建一个干净数据库，在第 10 周重放支付测试，检查余额和账本。课堂假供应商、已验证支付对象的事务代码、ESP32 的宿主状态机分别有本地验证路径。学员须另在自己的测试账号完成真实模型、支付验签与测试商户、生产候选环境、硬件和移动端。每项验收应证实它声称的具体运行环境。
