# free-llm-installer

把「免费 / 免 key 大模型」一键装进 WorkBuddy 自定义模型，并附带一个 Claude Code 桌面模型切换器。

> 目标：让普通人打开即用，优先用免费模型，不花冤枉钱。
> 当前版本：**v1.5.4**（2027-01-02 文档命令统一为 `curl.exe`，兼容 PowerShell；内置清单以实测为准，免费模型平均 2~4 周大轮换一次）。

## 目录结构

```
free-llm-installer/                # 本目录本身就是一个 WorkBuddy 技能根目录
├── SKILL.md                       # 技能清单（WorkBuddy 加载用）
├── scripts/
│   └── install_free_llms.py       # 安装 / 体检 / 探测免费模型的脚本
├── tools/                         # 可选的桌面工具
│   ├── claude_model_switcher.pyw  # tkinter 切换器 GUI（点哪个切哪个）
│   ├── Claude模型切换器.cmd        # 双击启动切换器
│   ├── ccproxy.py                 # Anthropic→OpenAI 本地网关（切换器依赖）
│   └── ccproxy-vision.cmd         # 拉起读图代理实例（3458 端口）
└── examples/                      # 配置模板（key 已脱敏为占位符）
    ├── models.json.example        # WorkBuddy 自定义模型模板（当前 12 档脱敏快照，2027-01-02）
    └── glm-profile.example.json   # Claude Code profile 模板
```

把本仓库根目录整体复制到 `~/.workbuddy/skills/free-llm-installer/` 即完成技能安装。

## 支持的免费模型

| 来源 | 模型 | 能力 | 备注 |
|---|---|---|---|
| 书生 Discovery（共享 key） | `Atria-Dawn` | 512K·文本+工具+推理 | Agent 最强，实测 4.0s |
| 书生 Discovery（共享 key） | `Sage-A1.5-1124` | 512K·多模态+工具 | 实测 1.1s |
| 书生 Discovery（共享 key） | `Sage-S2.1-Flash` | 512K·多模态+工具 | 思考链长，需 ≥2500 token 预算 |
| 智谱 BigModel | `glm-4-flash` | 文本+工具 | **永久免费，最快（0.9s）** |
| 智谱 BigModel | `glm-4v-flash` | 读图 | 免费读图，无工具，上限 1024 token |
| 智谱 BigModel | `glm-4.7-flash` / `glm-z1-flash` | 推理 / 纯推理 | 4.7 高峰易 429；z1 无工具调用 |
| Kilo 网关（免 key） | `kilo-auto/free` / `recursive/flint-v1.1:free` / `reflection/beam-contributor` 等 14 档 | 文本+工具+读图(omni) | 目录 01-02 恢复，双工具两轮连测稳定 2~5s |
| OpenCode Zen（须本地桥接 8787） | `flint-v1.1-free` 等 11 个 | 文本+工具+读图 | 名单频繁换血，以 `--report [4]` 为准 |

智谱需在其开放平台拿 API key（https://open.bigmodel.cn）；书生 Discovery 用 `--discovery-key` 或自动读回 `models.json`；Kilo 用字面量 `anonymous`。

## 使用

```bash
# 安装智谱 GLM 免费系列（需传 key，或自动从 models.json 读回）
python scripts/install_free_llms.py --zhipu-key <YOUR_ZHIPU_API_KEY>

# 安装书生 Discovery 免费 512K 三档
python scripts/install_free_llms.py --discovery-key <YOUR_DISCOVERY_API_KEY>

# 扫描 Kilo / Zen 当前免费候选（不写配置）
python scripts/install_free_llms.py --discover --dry-run

# 仅列出当前已装模型
python scripts/install_free_llms.py --list

# 一轮免费模型体检 + 国外平台探测
python scripts/install_free_llms.py --report

# 单独探测国外平台（OpenRouter 等）免费模型可达性
python scripts/install_free_llms.py --probe-foreign

# 无人值守自动刷新免 key 免费池（正式写配置，默认保留 Zen 桥接常驻）
python scripts/install_free_llms.py --sync
python scripts/install_free_llms.py --sync --dry-run   # 可选：只出结论不写配置
python scripts/install_free_llms.py --bridge-up        # 看门狗：只保活 Zen 桥接（适合高频定时任务）
```

### 定时自动刷新（Windows）

用普通终端执行（每 6 小时一轮，无黑框）：

```bat
schtasks /Create /TN "FreeLLM-AutoSync" /TR "\"C:\Users\DELL\.workbuddy\binaries\python\versions\3.13.12\pythonw.exe\" \"C:\Users\DELL\.workbuddy\skills\free-llm-installer\scripts\install_free_llms.py\" --sync" /SC HOURLY /MO 6 /F
```

`--sync` 默认自动按需拉起 `opencode serve:41234` + `zen_bridge:8787`，
把 Kilo + Zen 免 key 池一起两轮非流式双工具实测，任一轮 429/503 即否决；
**结束后默认保留桥接常驻**（写进配置的 Zen 模型指向 `127.0.0.1:8787`，停掉会连不上），
可用 `--stop-bridge-after` 改为测完即停、`--no-zen` 只扫 Kilo。
已装健康者留任优先，新候选须快 ≥1.0s 才顶替；自有 key 的智谱/书生模型永不自动删。
有变化才备份并原子写入 `models.json`，同时追加 `sync.log`；无变化零写入。
WorkBuddy 需重启才读到新列表；电脑重启后桥接不会自启，下次 `--sync` 会自动重新拉起。

**桥接看门狗（推荐与同步任务一起装）**：在对话里手动拉起的桥接会随工具会话被回收，
建议用计划任务每 10 分钟 + 登录时跑 `--bridge-up`（秒级、已存活则静默、不写配置）：

```bat
schtasks /Create /TN "FreeLLM-BridgeWatchdog" /TR "\"C:\Users\DELL\.workbuddy\binaries\python\versions\3.13.12\pythonw.exe\" \"C:\Users\DELL\.workbuddy\skills\free-llm-installer\scripts\install_free_llms.py\" --bridge-up" /SC MINUTE /MO 10 /F
schtasks /Create /TN "FreeLLM-BridgeOnLogon" /TR "\"C:\Users\DELL\.workbuddy\binaries\python\versions\3.13.12\pythonw.exe\" \"C:\Users\DELL\.workbuddy\skills\free-llm-installer\scripts\install_free_llms.py\" --bridge-up" /SC ONLOGON /F
```

只在实际拉起时写一行 `~/.workbuddy/bridge_watchdog.log`；验证（PowerShell / cmd 通用，勿省 `.exe`，否则 PowerShell 会把 `curl` 当成 `Invoke-WebRequest`）：`curl.exe -s --noproxy "*" http://127.0.0.1:8787/health`。

## 桌面切换器（tools/）

双击 `Claude模型切换器.cmd` → 弹出窗口，点哪个模型就切到哪个（写入
`~/.claude/settings.json` 并自动拉起需要的本地代理）→ **重启 Claude Code** 生效。

切换器支持：Kilo 文本 / 读图 Vision / DeepSeek-V4(付费，慎开自动模式) /
GLM-4.7 / GLM-4-Flash。要新增模型，在 `claude_model_switcher.pyw` 的
`MODELS` 里加一行即可（配合 `~/.claude/profiles/<name>.json`）。

## 安全提示

- `examples/models.json.example` 是 2027-01-02 线上 12 档配置的**脱敏快照**（7 个自有 key 档
  已替换为 `<YOUR_ZHIPU_API_KEY>` / `<YOUR_INTERNLM_API_KEY>` / `<YOUR_DEEPSEEK_API_KEY>` /
  `<YOUR_TOKENPLAN_API_KEY>`，5 个 Kilo 免 key 档保留字面量 `anonymous`），**真实 key 永不入库**。
- 不要把 `~/.workbuddy/models.json`、`~/.claude/profiles/*.json` 直接提交。
- DeepSeek-V4 是**付费**模型，Claude Code 开自动模式极易烧钱，默认别选它。

## 已知坑

- 智谱免费档（glm-4.6v / 高峰 glm-4.7）偶发 `429 / 1305 访问量过大` → 服务器过载，
  非配置问题，重试或错峰即可。
- Kilo 免费 worker 并发槽有限（`16/16`）→ 瞬态拥挤，几秒后重试。
- 推理模型（glm-z1 / omni）吃 token 多，`max_tokens` 要给足（≥1024），否则工具调用会被截断。
