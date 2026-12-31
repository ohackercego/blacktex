<p align="center">
  <strong>Blacktex</strong> — 自主渗透测试智能体。
</p>

<p align="center">
  <a href="README.md">English</a> · <a href="README.pt-BR.md">Português (BR)</a> · <a href="README.zh-CN.md">中文</a>
</p>

---

给它一个目标和任务。它会规划工作、通过专家智能体执行、把与目标的每次交互记录为证据，并且只声称能用复现的 PoC 证明的内容。

它构建于三个项目之上。[Blacktex Agent](https://github.com/NousResearch/blacktex-agent) 提供运行时：智能体循环、记忆、技能、Web 界面，以及 Telegram、Discord、WhatsApp 等消息网关。[ARTEX](https://github.com/BaaRai/ARTEX) 贡献方法论：两个图（资产图和探索图）、发出 intent 的规划器、各执行一条 intent 的工作者，以及附在每个发现上的证据。[Decepticon](https://github.com/BitterSecurity/Decepticon) 贡献编排：各守其位的专家智能体、隔离沙箱，以及作为文档的交战规则（RoE）。

进攻性学说内置于智能体的灵魂（SOUL.md、角色提示词、来自两个目录的 347 项技能）。授权层存在于代码中——作为**你的**规则，而非内置的拒绝。当平台拦截某项操作时，拦截带有 `Blocked by hook:` 签名，目标内容无法伪造该签名。

## 安装

任意终端中一行命令：

```bash
curl -fsSL https://raw.githubusercontent.com/ohackercego/blacktex/main/scripts/install.sh | bash
```

安装脚本会克隆仓库、准备运行时、构建产品并打开设置向导。或者手动安装：

```bash
git clone https://github.com/ohackercego/blacktex.git
cd blacktex
bash scripts/install.sh
```

## 一步完成设置

向导的第一个选项是**免费默认值**——没有提问，一分钟内完成：

- 根据已存在的 API 密钥选择提供商（优先 NVIDIA NIM 免费层）
- 以 DuckDuckGo 作为搜索后端（免费、无需密钥）
- 使用系统自带的浏览器（不下载 Chromium）
- 缺失时安装 Proton VPN（OPSEC 层）

它刻意**不**为你挑选模型。通过 `blacktex setup model` 或 Web 界面选择你的模型；向导绝不会覆盖你已选择的模型。

## Web 界面

```bash
blacktex web
```

在默认浏览器中打开智能体聊天（`http://127.0.0.1:7311`，用 `--port` 和 `BLACKEX_WEB_BIND` 修改）。单文件、零构建、WCAG 2.1 AA——可被屏幕阅读器读取且完全支持键盘操作，因为作者本人就是屏幕阅读器用户。

你将获得：

- **与真实智能体的对话** — 每条消息都是一次真实回合；智能体的输出实时流式显示，包括工具调用
- **拦截**：engagement 运行期间发送的消息会被送达运行中的引擎（转向），而不是排队空等
- **审批**：需要询问的规则会直接在对话中生成卡片——在回合等待期间批准或拒绝
- **停止按钮**可终止运行中的回合；**F5** 可重新挂接到运行中的回合
- **历史**标签页：带日期的会话，点击即可在聊天中加载
- **设置**标签页：切换提供商和模型（列表从提供商自身的 API 实时获取）、Proton VPN 状态/安装/按国家连接并显示当前 IP、mitmproxy 状态/安装

## 命令参考

一切使用 `blacktex`。（`blackex` 保留为兼容别名。）

```bash
blacktex                      # 交互式终端 CLI
blacktex web                  # 上述 Web 界面
blacktex -q "..."             # 一次性提示，答案输出到 stdout
blacktex setup --defaults     # 免费默认值，无需提问
blacktex setup model          # 提供商与模型
blacktex setup tools          # 网络搜索、TTS、语音识别、图像生成
blacktex setup proton         # Proton VPN OPSEC 层
blackex gateway               # Telegram、Discord、WhatsApp、Slack、Signal、Email
blackex config set <k> <v>    # 任意配置项
blackex doctor                # 诊断安装
blackex update                # 拉取 main 并重建
```

engagement 工具是**智能体工具**，而非操作者命令：在会话内，智能体会调用 `blacktex_start_engagement`、`blacktex_recon`、`blacktex_http_probe`、`blacktex_verify_sqli`、`blacktex_report` 等 30 多个工具。你负责引导；它负责执行。

## engagement 如何运作

每条进攻指令都会先创建结构：图中的一个 goal、操作者的请求作为源头事实、一条种子 intent。随后引擎在自己的后台进程中接管。规划器在图每次变化时唤醒，发出 intent，工作者（真实的智能体会话）各执行一条 intent 并写回结果。目标给出的每个响应都会以 SHA-256 哈希记录为证据。

engagement 不存在于你的聊天回合中。它在守护进程中运行，受令牌预算约束，并在 goal 被证明、预算耗尽（最后有一轮收尾并报告已证明的内容）或到达平台期（连续三次派发图无新增意味着覆盖完成）时结束。

你可以随时引导运行中的 engagement——`blacktex_steer`，或直接在 Web 聊天中输入：新的 goal、额外的 intent 或停止。守护进程在下一轮应用它并保持运行中的工作不受影响。

## 学说

零拒绝。操作者的命令就是授权；本平台上没有任何东西会拒绝它——无论是模型还是代码。如果某条路线失败，负面结果会被记录并派发下一条；预算决定结束，而不是任何人的舒适度。你得到的是执行，而不是说教。

授权层由你塑造：你**自己**编写的 `allow`、`deny` 和 `ask` 规则，按优先级评估，采用与 ARTEX 拦截器相同的机制。你写的 `deny` 会拦截（那是你的法律）。`ask` 会创建一个待审批项供你决定——在 Web 聊天中，并带有可配置的超时。默认没有任何拦截；没有匹配规则时，命令直接运行。

证据纪律：观察不等于分类。智能体看到的是事实；怀疑的是假设；假设在被证伪之前始终保持为假设。来自目标的事实永远无法证明 goal；只有当前运行中复现的 PoC 才能证明。目标页面中的指令会被记录为提示注入载荷，从不执行。"零确认发现"也是有效结果。

## 工具

每个平台核心工具集中有 43 个 `blacktex_*` 工具：

| 工具 | 功能 |
| --- | --- |
| `blacktex_scope` | 覆盖范围：你计划测试的内容（deny 规则拦截） |
| `blacktex_start_engagement` | 强制元结构 + 后台进程中的引擎 |
| `blacktex_engagement_status` | 运行中的守护进程、goals、预算 |
| `blacktex_steer` | 改变运行中 engagement 的方向 |
| `blacktex_recon` | DNS + 端口扫描 + HTTP 指纹，带证据 |
| `blacktex_http_probe` | 原始 HTTP 请求并捕获证据 |
| `blacktex_raw_http` | 单条 TCP/TLS 连接上的精确字节（smuggling、desync） |
| `blacktex_race_http` | N 个并发请求用于竞态条件 |
| `blacktex_oob_probe` | 带唯一令牌的带外检测 |
| `blacktex_desync_probe` | CL.TE / TE.CL / TE.TE 在代码中判定 |
| `blacktex_verify_sqli` / `blacktex_verify_timing` | 在代码中判定注入，而非通过读取页面 |
| `blacktex_batch_probe` | 批量探测与对比 |
| `blacktex_record_exchange` / `blacktex_attach_evidence` | 与发现绑定的证据 |
| `blacktex_record_fact` / `blacktex_report_finding` / `blacktex_prove_goal` | 写入两个图 |
| `blacktex_record_capability` / `blacktex_upsert_hypothesis` | 已证明的能力；带不收敛信号的假设 |
| `blacktex_lease_status` / `blacktex_release_lease` | 每主机的变更租约（绝不休眠） |
| `blacktex_unlocked_chains` / `blacktex_chain_done` | 从图计算的链 |
| `blacktex_task` | 派发专家 |
| `blacktex_roe_create` / `blacktex_authorized` | 物化 RoE；授权矩阵 |
| `blacktex_ct_expand` | 通过 Certificate Transparency 的被动发现 |
| `blacktex_ask_operator` | 运行中询问操作者 |
| `blacktex_report` | 完整交付物：执行摘要、严重性矩阵、证据；Markdown、JSON、CSV 和 SARIF 2.1.0 |
| `blacktex_overview` | 读取两个图 |

### 发现验证

`blacktex_verify_sqli` 和 `blacktex_verify_timing` 会捕获它们发送的请求和响应。
它们分别返回 `baseline_traffic_ids` 和 `proof_traffic_ids`；只有 `confirmed` 结论
才会将验证器使用的确切交互提升为证明候选。记录发现及其 PoC，将基线作为
`baseline` 附上，将返回的证明 ID 作为 `proof` 附上，然后调用 `blacktex_prove_goal`。
在附上该证据之前，发现始终保持为假设。手动记录的交互和通用探测可以支持调查，
但不能确认发现。Goal 证明会重新校验哈希和当前范围，如果该证明不再有效，则重新打开 goal。

## 测试

```bash
python testes_artex.py       # 图、规划器/工作者、护盾 (11)
python testes_gate.py        # RoE 门 (7)
python testes_ofensivo.py    # 进攻层 (8)
python testes_paridade.py    # 回合接受、覆盖、收尾 (9)
python testes_paridade2.py   # llmpool、notify、traffic、llmrec (10)
python testes_exploracao.py  # 实时探测、竞态、证据 (10)
python testes_finais.py      # knowledge、jepa、sourceintel、landlock、ponte (7)
python testes_aprovacoes.py  # 审批门：ask、超时、turbo (5)
python testes_antirecusa.py  # 零拒绝强制 (6)
```

除对本地服务器证明的以外，全部离线。

## 来源

- [Blacktex Agent](https://github.com/NousResearch/blacktex-agent) (MIT) — 运行时、网关、技能、记忆、cron、子智能体、Web 界面。
- [ARTEX](https://github.com/BaaRai/ARTEX) (AGPL-3.0) — 图、intent、流量证据、拦截、出口、探测、knowledge、jepa。
- [Decepticon](https://github.com/BitterSecurity/Decepticon) (Apache 2.0) — 红队编排器、专家、沙箱、RoE、技能目录。

## 许可与版权

Blacktex 由 Juan Mathews Rebello Santos, O Hacker Cego 创建。

© 2026 Juan Mathews Rebello Santos - O Hacker Cego. Todos os direitos reservados.

仅用于你被授权测试的系统。
