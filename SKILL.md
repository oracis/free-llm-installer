---
name: free-llm-installer
slug: free-llm-installer
displayName: 免费 LLM 一键安装
version: 1.5.4
description: 一键安装并实测验证已验证可用的免费 LLM 到 WorkBuddy/Claude Code，无需注册、无需 API Key。覆盖「扫描网关目录 → 测速择优 → 安装写入 → 验证 → 监控」全流程。当用户说「装免费模型」「加免费模型」「免费 LLM」「免费模型一键装」「只要最快的前几个」「只留最好的 5 个」「模型太多挑花眼」「模型列表精简」「测一下免费模型谁快」「免费模型速度排名」「帮我找免费模型」「扫描免费模型」「挑一个最快的免费模型」「验证免费模型可用吗」「免费模型怎么接入」「帮我配几个免费模型」「监控免费模型」「免费模型挂了吗」「kilo 网关」「kilo-auto」「nemotron 免费」「space-bunny」「flint-v1.1-free」「智谱 glm 免费」「zhipu 免费」「glm-4-flash」「glm-4.7-flash」「glm-z1-flash」「glm-4v-flash」「书生 Discovery 免费」「Atria-Dawn」「Sage-A1.5」「探测国外免费模型」「优先用免费模型」时使用。也用于验证已有免费模型配置是否真的可用（tool calling 是否支持、是否限流、是否支持读图），以及定期 watch 监控免费模型是否下线/限流/失去工具调用能力。
agent_created: true
---

# 免费 LLM 一键安装与实测验证

## 核心原则

**「标 free」不等于「真能用」。** 本技能内置的模型都是逐个发真实请求
（含 function calling）验证过的。使用者不需要自己再验证一遍。

已踩过的坑，不要重复：

|坑 | 表现 | 正确做法 |
|---|---|---|
| 模型 id 被简化 | `kilo-auto-free` → 401 PAID_MODEL_AUTH_REQUIRED | 必须写完整 `provider/model:free` |
| 空 apiKey | 回落宿主平台 token → 鉴权失败 | Kilo 用字面量 `"anonymous"`；智谱填真实 key |
| 假多模态 | 返回 200 但 `image_tokens=0`，模型瞎猜 | Kilo 纯文本模型写 `supportsImages: false`；omni 经 base64 图实测可识别，写 `true` |
| 假工具调用 | 能对话但从不返回 `tool_calls` | 必须发带 `tools` 的请求实测；glm-z1-flash / glm-4v-flash 不输出结构化工具调用，标记 `supportsToolCall: false` |
| Cloudflare拦 UA | 403 `code:1010` | 必须带浏览器 User-Agent（脚本已内置） |
| **Zen 免费层封 API 直连（2026-10-11）** | 免费模型直连 403 | 直连无解，但可经**本地 zen_bridge**（8787）使用；脚本已能自动探测桥接，活着才把 Zen 列为候选 |
| **Zen 的 403 有两种，别混** | `not available in your country` vs `can only be used from within OpenCode` | 前者=**地区封锁，客户端内也不可用**（大陆等于没有）；后者=仅客户端内可用。判 GEO 要放在判 403 之前，否则误报可用 |
| **WorkBuddy ≥5.8.0 拒纯空白 key** | 单空格 `" "` 被 UI 判为「未配置接口地址或 API key」标红禁用 | Kilo 用 `anonymous`（实测 200，trim 后非空可过校验） |
| **Kilo 假 key 会 401** | `Bearer free`/`x`/`0` → 401 INVALID_TOKEN | Kilo 匿名 token 只有两个：空串和字面量 `anonymous`。占位一律用 `anonymous` |
| **智谱免费档高峰过载** | glm-4.7-flash 高峰 429；glm-4.6v-flash 持续 1305「访问量过大」 | 日常用 `glm-4-flash`（永久免费·最稳）；`glm-4.7-flash` 非高峰用；`glm-4.6v-flash` 暂不可用 |
| **推理模型吃 token** | max_tokens 太小 → 响应被截断成无 `choices` | 推理模型 verify/probe 时 `max_tokens` 给到 ≥400~600 |
| **只看首字延迟会选错模型** | nemotron-3.5-super-vl 首字 1.26s 全场第一，但工具调用要 30.8s | 排序口径必须是「首字 + 工具调用」综合耗时（`--pick` 已内置） |
| **来源没扫到 ≠ 模型更差** | Kilo 目录超时 / 桥接没起时，`--pick` 会把那个源的已装模型当「没入选」删掉（实删过 space-bunny、beam-free） | 只在「来源扫成功」时淘汰；否则原样保留并提示（`--pick` 已内置） |
| **Kilo 目录端点会读超时** | 刚跑完并发测速后 `api.kilo.ai/.../models` 偶发 timeout，导致候选为 0 | 拉清单一律重试 3 次（已内置），不要一次失败就判定下线 |
| **`isFree` 比定价可靠** | `pricing.prompt=="0"` 会把 lyria（按首收费的音乐模型）当免费模型 | 优先读 `isFree`；并用 `output_modalities==["text"]` 排除非聊天模型 |
| **Zen 会按出口 IP 封禁（FreeTierError）** | 桥接返回 200 但 `parts` 空、tokens 全 0，日志 `in=0 out=0`；真实错误埋在 `info.error.data.message`：`detected abusive traffic from this IP` | 与账号和配置无关，换出口 IP 才能解。**必须看 `info.error` 才能定位**，否则会误判成「模型挂了」。自检用 `python scripts/zen_check.py`（会打印当前出口 IP） |
| **清 `HTTP_PROXY` 不等于直连** | 清空环境变量后 opencode 仍走系统代理（Go 会读 Windows 注册表代理设置），`NO_PROXY=*` 也不一定生效 | 判断出口 IP 用 `curl.exe https://ipinfo.io/ip` 对比，别看配置。Cloudflare 的 `cf-ray: ...-LAX` 是边缘节点，**不代表**出口在洛杉矶 |
| **`openrouter/free` 是聚合路由** | 排在 Kilo 免费榜首，但首选模型每轮不同，快慢不可控 | 候选里排除 id 含 `openrouter` 的别名；它不是 OpenRouter 平台，别混淆 |
| **`:free` 后缀造不出免费档**（2026-11-02 实测） | `minimax/minimax-m2.5:free`、`z-ai/glm-5:free`、`moonshotai/kimi-k2.5:free`、`deepseek/deepseek-r1-0528:free` 全部返回 `The requested model does not exist` | 这些系列在 Kilo 上**只有付费版**（`isFree=false`），`:free` 后缀无效。加模型前先查 `/api/gateway/v1/models` 的 `isFree` 字段，或直接发一次请求验证，别照抄文档 ID |
| **免费池会整体限流**，Zen 尤其严重 | Zen 直连免费模型返回 `FreeUsageLimitError`（"Free usage limit reached"）；`beam-free` 是 `RegionError`（地区封锁） | Zen 免费层不保证可用，且「能列出来」≠「能调用」。2026-11-02 实测 Zen 8 个免费模型**全部不可用**（7 限流 + 1 地区封锁）；此后主力为书生 Discovery + 智谱 + Zen 桥接；Kilo 免 key 池于 2027-01-02 恢复（14 免费档、双工具 11/14 通过），可重新作免 key 主力 |
| **Kilo 免费池也会整批挂掉** | `recursive/flint-v1.0:free` 返回 `503 no upstreams available`（仍列在目录里，但已无后端） | 目录存活 ≠ 模型可用，**必须实发请求**，重点查 `503`/`429`：429 是高峰限流可重试，503 是真下线 |
| **Zen 免费额度是硬上限，不是限流**（2026-11-02 实测） | `FreeUsageLimitError`："Free usage limit reached. Free models work in OpenCode; subscribe to OpenCode Go" | 这是**订阅制硬门槛**，退避也没用，短期恢复不了 → 直接从候选剔除。区别于 Kilo 的 429 `PROMOTION_MODEL_LIMIT_REACHED`（限流高峰，约 20min 自恢复） |
| **WorkBuddy bash 会回收后台进程树**（2026-11-02 实测） | `opencode serve` / `zen_bridge` 用 `&` / `nohup` / `cmd start` 启动，命令一结束就被杀，`/health` 报"连接被拒" | Git Bash 里 `setsid` 不存在。唯一可行解：Python `subprocess.Popen(..., creationflags=DETACHED_PROCESS(0x8)|CREATE_NO_WINDOW(0x08000000))` |
| **HTTP_PROXY 会劫持 localhost 请求**（2026-11-02 实测） | 环境有 `HTTP_PROXY=127.0.0.1:3630`，curl/python 请求 127.0.0.1 被塞进代理，报"目标计算机积极拒绝"假象 | 本地桥接探测一律用 `urllib.request.build_opener(urllib.request.ProxyHandler({}))` 或 `curl.exe --noproxy '*'`。**看到"连接被拒"先排除代理，再怀疑进程** |
| **智谱 `glm-4.7-flash` 高峰限流严重** | 错误码 `1305`「该模型当前访问量过大」，连测 3 次只有 1 次通过 | 常驻首选用 `glm-4-flash`（永久免费，连测 3/3 通过，工具调用 0.85s）。4.7 只作非高峰备用 |
| **-workbuddy 加密 apiKey 是 dict**（2026-12-22 / 2027-01-01 实测） | `--verify` 报 `TypeError: can only concatenate str (not "dict") to str`，误判所有模型不可用 | models.json 里 key 形如 `{"$wbEncrypted":...}`；脚本绕过宿主直连，拿不到明文。`_post` 已改为返回明确提示；安装时原样读回 dict 即可，验证请在 WorkBuddy 内做或传明文 key |
| **推理模型空正文 ≠ 失效**（2026-12-22 实测） | `Sage-S2.1-Flash` 给 600 token 时 HTTP 200 但 `content` 空（思考链吃 1600+）；`glm-4v-flash` 给 2500 报 400 code 1210 | 推理档 `max_tokens` ≥2500；`glm-4v-flash` 上限 1024，给 1000。看正文前先确认 token 预算 |
| **Kilo 目录端点会阶段性读超时**（2026-12-22 / 2027-01-01 连续复现，**2027-01-02 已恢复**） | `/api/gateway/v1/models` 3×40s 全部读超时，`--discover` 报「没有扫到任何候选」；01-02 复测 0.69s / 650KB / 484 模型恢复正常 | 目录挂 ≠ 模型挂：故障期间直连已知 ID 仍可用（`flint-v1.1:free` 5.5s、`nemotron-3.5-lightning:free` 13.7s）。别据目录失败删除已装模型（脚本已内置保护），隔天再复测 |
| **Zen 皇冠模型彻底删除**（2026-12-14 / 12-22 实测） | `space-bunny-free` / `longcat-2.5-preview-free` / `pulse-alpha` 从全量目录消失，切换器 profile 成空指向 | 新皇冠 `flint-v1.1-free`（2.3s，并行双 tool_use 全通）；Zen 免费名单 11 个，须经桥接 8787 调用 |
| **旧免费 ID 持续下架** | `cohere/north-mini-code:free` 404、`reflection/beam-free` 从 Zen 删除、`nvidia/nemotron-3.5-super-vl:free` 直连 25s 超时 | 默认清单已剔除；每次 `--pick` / `--report` 必须真发请求，不照抄历史名单 |

## 内置模型（2027-01-01 复核；耗时来自 2026-12-22 全量实测）

### 当前可靠免费梯队（本机 `models.json` 主力）

| 模型 id | 端点 | 上下文 | 工具调用 | 读图 | 实测耗时 |
|---|---|---|---|---|---|
| `glm-4-flash` | 智谱 BigModel（需 key） | 128k | ✅ | ❌ | **0.9s（最快）** |
| `glm-4v-flash` | 智谱 BigModel（需 key） | 128k | ❌ | ✅ | 0.7s（免费读图，上限 1024 token） |
| `Sage-A1.5-1124` | 书生 Discovery（共享 key） | 512k | ✅ | ✅ | 1.1s（多模态·A1.5 新版） |
| `Atria-Dawn` | 书生 Discovery（共享 key） | 512k | ✅ | ❌ | 4.0s（Agent 最强，512K） |
| `Sage-S2.1-Flash` | 书生 Discovery（共享 key） | 512k | ✅ | ✅ | 27.2s（思考链 1600+，需 ≥2500 token 预算） |

> ⚠️ `glm-4v-flash` **不输出结构化工具调用**，只能聊天/读图用，不能进 agent 循环。
> ⚠️ 智谱与书生 key 都会从 `models.json` 自动读回（WorkBuddy 加密 dict 原样带回），
> 自愈（`--auto` / `--pick`）时不丢；新机首次安装用 `--zhipu-key` / `--discovery-key`。
> ⚠️ 书生 Discovery 三档共享同一个 key，`reasoning.defaultEffort="off"`，
> `compat.thinkingFormat="qwen-chat-template"`；`Sage-S2.1-Flash` 延迟高，别当常驻主力。

### 备选池（免 key / 桥接，不稳定或需人工起链路）

| 来源 | 代表模型 | 状态（2027-01-02） |
|---|---|---|
| **Kilo Gateway**（免 key） | `kilo-auto/free`、`recursive/flint-v1.1:free`、`reflection/beam-contributor` 等 14 档 | ✅ **目录已恢复**（0.69s / 484 模型）；双工具 11/14 通过，稳定 2~5s，免 key 可用 |
| **OpenCode Zen**（须桥接 8787） | `flint-v1.1-free`（皇冠，2.3s）、`deepseek-v4.1-flash-free`、`iceman-free`、`nemotron-3.5-super-vl-free` 等 11 个 | 目录 144 模型 / 11 免费；12-22 经桥接实测 10 可用（`jev-1.13-free` 上游 502）；桥接未起时不可用 |

> ⚠️ `space-bunny-free` / `longcat-2.5-preview-free` / `pulse-alpha` 已从 Zen 全量目录**彻底删除**，
> 切换器皇冠 profile 已迁移至 `zen-flint`（`flint-v1.1-free`，端口 3463）。
> ⚠️ Kilo 429 `PROMOTION_MODEL_LIMIT_REACHED` 是**限流高峰**（约 20min 自恢复），
> 和 Zen 的 `FreeUsageLimitError`（订阅硬上限）性质不同，别混。

#### Kilo 免费池实测（2027-01-02，双 `get_weather` 工具调用基准）

目录 `/api/gateway/v1/models` 共 484 模型；按 `isFree=true` 筛出 **14 个免费档**
（其中 `reflection/beam-contributor`、`stealth/glyph-cluster` **不带 `:free` 后缀**，只按后缀扫会漏）。
瞬时有 3 个失败（429 / 503 ×2），**两轮连测均已通过的是以下 4 个**：

| 模型 id | 上下文 | 首轮 | 复测 | 备注 |
|---|---|---|---|---|
| `kilo-auto/free` | 256K | 2.0s / 2 tool | 2.0s / 2 tool | **最稳·免 key 首选**（自动路由） |
| `recursive/flint-v1.1:free` | 262K | 4.9s / 2 | 4.4s / 2 | 稳定 |
| `reflection/beam-contributor` | 1M | 1.9s / 2 | 3.9s / 2 | `beam-free` 后继，1M 稳定 |
| `nvidia/nemotron-3-ultra-550b-a55b:free` | 1M | 1.8s / 1 | 2.6s / 1 | 快，但本基准只调 1 次工具 |

其余单次通过但抖动/未复测：`upstage/solar-mini-4-5-free`（524K，1.7s→13.5s）、
`nvidia/nemotron-3.5-lightning:free`（1M，1.9s/1→14.2s/2）、
`liquid/lfm-3-1.7b:free`（262K，2.6s）、`~recursive/flint-latest:free`（262K，5.7s）、
`stealth/glyph-cluster`（256K，6.6s）、`scaledown/toolcall:free`（1M，26.4s，仅 1 tool）。
失败：`prime-intellect/intellect-4:free`（首轮 2.7s，复测 429）、
`particle-ai/particle-1:free`（429）、`nvidia/nemotron-3.5-super-vl:free` 与
`nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free`（均 HTTP 503 上游暂不可用）。
> 沿用踩坑表铁律：**单次采样不可信**，加模型前至少两轮实发请求；`scaledown/toolcall:free`
> 在 01-01 连接失败、01-02 已恢复，说明 Kilo 故障多为短时上游波动。

### 智谱 BigModel 梯队（需 key，但有**永久免费**档）
> 用 `--zhipu-key <KEY>` 安装；key 形如 `xxxxxxx.YYYYYYYY`（用户已有，见 glm profile）。
| 模型 id | 免费性质 | 工具调用 | 读图 | 推理 |
|---|---|---|---|---|
| `glm-4-flash` | 永久免费 | ✅ | ❌ | ❌ | 日常主力·最稳 |
| `glm-4.7-flash` | 免费·高峰易 429 | ✅ | ❌ | ✅ | 带推理·质量更好，不作常驻 |
| `glm-z1-flash` | 完全免费 | ❌ | ❌ | ✅ | 数学/代码推理，不输出结构化工具（仅聊天/推理用） |
| `glm-4v-flash` | 永久免费 | ❌ | ✅ | ❌ | 免费读图，无工具（仅聊天/读图用） |

> **Claude Code 切换器只放支持工具调用的模型**（glm-4-flash / glm-4.7-flash），
> 因为 Claude Code 靠工具调用干活；z1/v 不加切换器（会断 agent 循环），仅 WorkBuddy 聊天用。

### 已移除 / 不可用
- ~~`reflection/beam-free`~~：从 Zen 全量目录彻底下架。
- ~~`cohere/north-mini-code:free`~~（Kilo）：HTTP 404 `model does not exist`，2026-12-22 已从 `models.json` 删除。
- ~~`space-bunny-free`~~（Zen）：全量目录已删，切换器改指 `zen-flint`。
- `glm-4.6v-flash`：持续 1305 服务器过载，用户侧无解，不加。
- `nvidia/nemotron-3.5-super-vl:free`（Kilo）：2027-01-01 直连 25s 超时，01-02 复测 HTTP 503 上游暂不可用，暂不加。
- `scaledown/toolcall:free`（Kilo）：2027-01-01 连接失败，01-02 已恢复（26.4s / 1 tool），太慢不入首选。

## 国内外平台免费格局（时效内 + 效果好）

| 平台 | 免费模型 | 状态 | 能力 | 本机可达 |
|---|---|---|---|---|
| **书生 Discovery**（共享 key） | Atria-Dawn / Sage-A1.5-1124 / Sage-S2.1-Flash | ✅ 免费·512K | 文本/工具/推理/读图 | ✅ 直连 200 |
| **智谱 BigModel**（需 key） | GLM-4-Flash / GLM-4.7-Flash / GLM-Z1-Flash / GLM-4V-Flash | ✅ 永久/限时免费 | 文本/工具/推理/读图 | ✅ 直连 200 |
| **OpenCode Zen**（须桥接） | 11 个 `-free`，皇冠 `flint-v1.1-free` | ⚠️ 名单频繁换血 | 文本/工具/读图 | ⚠️ 仅桥接 8787 |
| **Kilo 网关**（免 key） | 14 免费档，首选 `kilo-auto/free` / `flint-v1.1:free` / `beam-contributor` | ✅ 目录 01-02 已恢复 | 文本/工具/读图(omni) | ✅ 直连 2~5s 稳定 |
| **硅基流动 SiliconFlow**（需国内手机注册） | GLM 系列蒸馏 / DeepSeek-R1-Distill 等 | ✅ 免费·1K RPM | 文本为主 | 本机暂无 key |
| ~~**OpenRouter**~~ | ~~19 个 `:free` 模型~~ | **已移除**：清单免 key 可读但调用必须有自己的 key，本机长期无法注册 | — | — |
| Groq / Together / HF / Mistral / Google | 各有免费档 | ❌ 国内被 CF/代理封 | — | ❌ 不可达/需 key |

**结论**：本机最稳的免费组合 = **书生 Discovery 3 档（512K，Atria-Dawn 主力）+ 智谱 GLM-4-Flash / GLM-4V-Flash**（永久免费·最快，覆盖工具调用与读图）+
**Zen 桥接 / Kilo 免 key** 作零注册兜底（2027-01-02 Kilo 目录恢复、14 免费档两轮连测稳定 2~5s，免 key 场景可优先试 Kilo）。DeepSeek-V4 是**付费**的，自动模式易烧钱，非必要别用。

## 执行流程

### 场景 A：用户要装免费模型

```bash
python scripts/install_free_llms.py                        # 装默认免费梯队 + 验证
python scripts/install_free_llms.py --zhipu-key KEY        # 装智谱 GLM 永久免费梯队
python scripts/install_free_llms.py --discovery-key KEY    # 装书生 Discovery 免费 512K 三档
```

不传 key 时会自动从现有 `models.json` 读回（含 WorkBuddy 加密对象，原样带回）。
建议把 `glm-4-flash`（最快）或 `Atria-Dawn`（512K Agent）设为默认。

### 场景 A+：只要最快的几个（推荐，别把模型列表塞满）

```bash
python scripts/install_free_llms.py --pick            # 全量测速，只留最优 5 个
python scripts/install_free_llms.py --pick --top 3    # 只要 3 个
python scripts/install_free_llms.py --pick --dry-run  # 只看排名不写文件
```

`--pick` 是唯一会**删**模型的命令，靠两级漏斗做决策：

1. 扫 Kilo 目录 + Zen 目录 + 本地桥接，去重得候选（通常 20~30 个）
2. 每个候选发 1 个流式请求量 TTFT，按首字排序
3. 只对最快的 `top×4` 个发带 `tools` 的请求，验工具调用
4. 按 **`首字 + 工具调用秒数`** 综合排序，取前 N 写进 `models.json`

淘汰口径：调不动工具的直接出局（装进 WorkBuddy 只会让 agent 循环空转）；
能调工具但综合更慢的排序落后。**来源没扫到的整批保留**，不算输。
写入前自动备份到 `~/.workbuddy/backups/models.json.bak-install-free-*`，并且**只保留最近 3 份**（`MAX_BACKUPS`），旧的自动删。

实测参考（2026-10-19，26 个候选，并发 6，全程 3 分钟）：

| # | 模型 | 首字 | 工具调用 | 综合 | 来源 |
|---|---|---|---|---|---|
| 1 | `reflection/beam-free` | 1.71s | 2070ms | 3.78s | Kilo |
| 2 | `cohere/north-mini-code:free` | 2.99s | 1633ms | 4.63s | Kilo |
| 3 | `dots-studio/dots-3-note-preview:free` | 3.04s | 2654ms | 5.70s | Kilo |
| 4 | `deepseek-v4.1-flash-free` | 2.52s | 3417ms | 5.94s | Zen |
| 5 | `space-bunny-free` | 4.04s | 1926ms | 5.97s | Zen |

> 注意：`--pick` 只衡量**速度**和**能不能调工具**，不衡量回答质量。
> free 池波动大（同一模型跨轮次首字能从 1.9s 到 13s），结论有时效性，隔几天可重跑。

## 扫描与测速的实现细节（原 free-llm-bench 并入）

`--pick` 前两级漏斗的完整实现见 `references/scan_bench.py`（可独立复用于自建选型面板）。要点：

**两条网关链路**：

| 来源 | 目录端点 | 鉴权 | 调用路径 |
|---|---|---|---|
| Kilo | `https://api.kilo.ai/api/gateway/v1/models` | anonymous | 直连 `api.kilo.ai` |
| Zen | `https://opencode.ai/zen/v1/models` | 无 | 经本地桥 `127.0.0.1:8787`（zen_bridge → opencode serve） |

`scan_candidates()` 返回 `[(model_id, source, ctx_tokens_k)]`：Kilo 过滤 `isFree` + 有文本输出 + 排除 openrouter 别名；Zen 过滤 `-free` 后缀或白名单。

**测速（`_bench_one`）四条铁律**：

1. **每个 SSE 帧都按 JSON 解析**。帧是 `{"error": ...}` 就判**不可用**（返回 `None`）——
   即使已经见过首字也不算快。桥接器可能先发一个假 role 帧再发 error，别被骗。
2. TTFT = 首个真实 content delta 的时刻减请求起点。
3. 超时（如 25s）或异常 → `None`（红色「超时/挂」）。
4. 返回值驱动三态 UI：绿=响应（显示 TTFT 秒）、灰 `—`=未测、红=不可用。

**并发**：用 `ThreadPoolExecutor`（约 8 workers）压总时长，future 完成即刷新 UI。
**排序**：按 TTFT 升序、剔除 `None`，第一名即「最快免费模型」。
**注意**：free 池变动频繁，**测速时必须现场重扫**，绝不信任陈旧静态列表；
8787 桥没起 → Zen 全体超时，要探测并降并发而不是整轮报失败。

### 场景 B：用户要验证已有配置

```bash
python scripts/install_free_llms.py --verify           # 并发 3（默认）
python scripts/install_free_llms.py --verify --jobs 6  # 并发 6，快一倍
```

发真实请求逐个验证。标记 `supportsToolCall:false` 的模型（glm-z1/v）只验证对话可用，不要求工具调用。
常见失败原因：
- `429` → 免费池高峰限流，等几分钟重试，**不是配置错**
- `401` → apiKey 写错或 id 被简化
- `未调工具` → 该模型不支持 function calling，不能用于 agent
- `HTTP404` → 模型已下线，用 `--discover` 看当前清单

### 场景 C：用户问「现在还有哪些免费模型 / 哪家又出新货了」

```bash
python scripts/install_free_llms.py --discover                # 三源扫描 + 差集
python scripts/install_free_llms.py --discover --install-new  # 扫到就装上
python scripts/install_free_llms.py --discover --bench-new    # 先测速再决定装不装
python scripts/install_free_llms.py --probe-foreign           # 只看国外平台通不通
```

`--discover` 扫三源：**Kilo 目录**（免 key 直连）、**OpenCode Zen 目录**（须经本地
桥接）、**本地桥接**（决定 Zen 那批到底能用还是摆设）。输出会标「已装/新发现」，
并带能力列（工具 / 读图）——能力位取自网关元数据，不是猜的：

- `isFree` 比 `pricing==0` 可靠（lyria 定价 0 但按首收费）
- `output_modalities == ["text"]` 才留（排除音乐/绘图模型）
- `supported_parameters` 含 `tools` → 声明支持工具调用
- `input_modalities` 含 `image` → 真读图

**注意**：新扫到的模型不在实测清单内，务必 `--verify` 确认工具调用再推荐。
`--refresh` 是旧名，等价于 `--discover --install-new`（保留兼容）。

`--probe-foreign` 现在**只报网络可达性，不拉清单**：Groq/Together/HF/Mistral/Google
的目录端点都要 Authorization，免 key 拉不到；国内直连又基本被 CF/代理拦。
**OpenRouter 已整体移除**——公开清单虽免 key 可读，但真正调用必须有自己的 Key。

### 场景 D：用户要定期巡检（定时任务 / 每周报告）

```bash
python scripts/install_free_llms.py --report          # 一轮完整体检，输出汇总
python scripts/install_free_llms.py --watch           # 常驻后台，状态变化才报告
python scripts/install_free_llms.py --bench           # 单看速度排名
python scripts/zen_check.py                           # 单独测 Zen 免费模型 + 打印出口 IP
```

`--report` 适合做成自动化（每周跑一次，出变化报告）。报告含四段：
`[1]` 已装模型连通性+工具调用（并发）；`[2]` **速度排名**（只测上一步通过的，
按首字排序，前 N 名有分隔线）；`[3]` **新模型扫描**（三源差集，只列前 N 个）；
`[4]` **OpenCode Zen 通道**——检测 opencode 客户端 + 桥接状态、拉
`https://opencode.ai/zen/v1/models` 目录筛免费模型、逐个直连探测判可用性，
与上次巡检对比新增/消失。状态存 `~/.workbuddy/opencode_zen_state.json`。
`--watch` 长期挂机（Windows 可交给计划任务），每 30 分钟一轮，只在状态变化时打印。

> 若 `models.json` 里 key 是 WorkBuddy 加密对象，`[1]` 可用性会全报「加密对象无法直连」、
> `[2]` 测速跳过——此时以 `[3]` 目录扫描和 `[4]` Zen 通道为准；要真测本机模型请在
> WorkBuddy 内验证，或临时用明文 `--zhipu-key` / `--discovery-key` 跑。
> 2027-01-01 `[4]` 段实测：Zen 144 模型 / 11 免费，9 个 429 限流、2 个地区封锁
> （`jev-1.13-free`、`muse-ember-1.1-free`），新增 `crux-alpha-free`。

### 场景 E：免费模型随时失效 —— 自动巡检与一键重选

免费池最大的问题是**随时失效或变慢**，等用户发现「今天特别卡」往往已经跑了很多轮。
解决办法是让桥接启动时顺手体检：

```bash
python scripts/install_free_llms.py --auto             # 轻量巡检（约 10s），坏了才重选
python scripts/install_free_llms.py --auto --repick    # 无视健康状态，强制全量重选
```

`--auto` 的判定（任一成立才触发重选）：
1. 「能对话 + 能调工具」的不足 `--top` 个
2. 能用的里面最慢那个，首字超过 `--slow-ttft`（默认 8s）
3. `--repick`

三道刹车，缺一个都会被免费池的抖动带偏：
- **单次失败重试一次**：实测刚跑完全量测速马上再测，就有一个模型 RATELIMIT；
  不重试会白跑 1 分半还改配置
- **巡检最小间隔 `--min-interval`（默认 20 分钟）**：桥接被反复拉起时
  （切模型、重启客户端）不重复刷请求
- **重选冷却 `--cooldown`（默认 6 小时）**：真正全量重选很贵，不能频繁做

桥接侧用 `--autopick` 挂上去（后台线程 + 延迟 25s，不阻塞请求）：

```bash
python zen_bridge.py --port 8787 --sdk-port 41234 --auto-start --autopick
```

用户手动入口是桌面快捷方式「模型管理器」（`~/.local/bin/model_manager.pyw`，用系统
Python 跑，受管 Python 没 tkinter）。它用 Tab 把两套模型分页管理：第一页
「WorkBuddy 免费模型」= 本脚本的 GUI（表格 + 重新择优/先看一眼/快速体检/撤销改动），
第二页「Claude Code 模型」= Claude 模型切换器。两页改的是两套独立配置
（`~/.workbuddy/models.json` vs `~/.claude/settings.json`），唯一交集是共享的桥接，
所以免费模型页测速时会检测并自动降并发。
原来的 `免费模型面板.cmd` / `Claude模型切换器.cmd` 已合并进这一个入口；
`free_llm_panel.pyw` / `claude_model_switcher.pyw` 仍保留可单独运行，但日常不必再点。

**注意**：改完 `models.json` 后 WorkBuddy 要重启才读到新列表 —— 自动改动只能
保证「下次打开是好用的」，不能热更新正在跑的会话。

### 场景 E+：无人值守自动刷新（`--sync`，定时推荐）

`--auto` 依赖桥接被拉起，`--watch` 只报告不写配置；要真正做到「免费池变了自动跟进、
不用等新版 skill」，用 `--sync` 配 Windows 计划任务：

```bash
python scripts/install_free_llms.py --sync             # 正式写配置（默认保留 Zen 桥接常驻）
python scripts/install_free_llms.py --sync --force     # 忽略 6h 冷却，立刻跑一次
python scripts/install_free_llms.py --sync --sync-rounds 3 --sync-gain 2.0 --top 5
python scripts/install_free_llms.py --sync --no-zen             # 只同步 Kilo，不拉桥接
python scripts/install_free_llms.py --sync --stop-bridge-after  # 仅本次测完停桥接
python scripts/install_free_llms.py --sync --dry-run            # 可选：只出结论不写配置
python scripts/install_free_llms.py --bridge-up       # 看门狗：只保活桥接，不扫目录不写配置
```

**Zen 桥接自动拉起 + 常驻**：`--sync` 默认通过 `ZenBridgeSession` 按需拉起
`opencode serve:41234` + `zen_bridge:8787`（约 2~3s 就绪），把 Zen 免费目录一起
纳入两轮实测与择优；**结束后默认保留常驻**——写进 `models.json` 的 Zen 模型指向
`127.0.0.1:8787`，WorkBuddy 自身不会启动桥接，停掉就会变成「装了却连不上」的死条目。
仅显式加 `--stop-bridge-after` 才逆序停掉并清理临时日志（进入时桥接已存活则一律复用、
不负责停止）。启动失败自动降级为「仅 Kilo」，不中断整轮同步。默认并发降到 3，
避免 Kilo + Zen 混测推高 429。注意电脑重启后桥接不会自启，下次 `--sync` 会重新拉起。

Windows 计划任务（普通终端执行，每 6 小时；`pythonw.exe` 无黑框）：

```bat
schtasks /Create /TN "FreeLLM-AutoSync" /TR "\"C:\Users\DELL\.workbuddy\binaries\python\versions\3.13.12\pythonw.exe\" \"C:\Users\DELL\.workbuddy\skills\free-llm-installer\scripts\install_free_llms.py\" --sync" /SC HOURLY /MO 6 /F
```

**桥接看门狗（与同步任务配套，普通终端执行）**：在 WorkBuddy 对话里手动拉起的后台进程会随
工具会话被 Job Object 回收，光靠每 6 小时的 `--sync` 最多会有 6 小时空窗。用计划任务跑
`--bridge-up`（秒级完成、已存活则静默、只拉起不停止、不读写 `models.json`）：

```bat
:: 每 10 分钟保活（主力）
schtasks /Create /TN "FreeLLM-BridgeWatchdog" /TR "\"C:\Users\DELL\.workbuddy\binaries\python\versions\3.13.12\pythonw.exe\" \"C:\Users\DELL\.workbuddy\skills\free-llm-installer\scripts\install_free_llms.py\" --bridge-up" /SC MINUTE /MO 10 /F

:: 登录时立即拉起（避免开机后等第一轮）
schtasks /Create /TN "FreeLLM-BridgeOnLogon" /TR "\"C:\Users\DELL\.workbuddy\binaries\python\versions\3.13.12\pythonw.exe\" \"C:\Users\DELL\.workbuddy\skills\free-llm-installer\scripts\install_free_llms.py\" --bridge-up" /SC ONLOGON /F
```

验证 / 卸载：

```bat
schtasks /Run /TN "FreeLLM-BridgeWatchdog"
curl.exe -s --noproxy "*" http://127.0.0.1:8787/health
type "%USERPROFILE%\.workbuddy\bridge_watchdog.log"
:: 卸载：schtasks /Delete /TN "FreeLLM-BridgeWatchdog" /F
::      schtasks /Delete /TN "FreeLLM-BridgeOnLogon" /F
```

> ⚠️ Windows 的 **PowerShell** 里 `curl` 是 `Invoke-WebRequest` 的别名，不认 `-s` / `--noproxy`，
> 会表现为报错或「没反应」。所以全文一律写 **`curl.exe`**（cmd / PowerShell 均可用）；
> 若用 PowerShell 原生命令，等价写法是
> `(Invoke-WebRequest -Uri 'http://127.0.0.1:8787/health' -UseBasicParsing -TimeoutSec 3).Content`。
> 另外桥接只绑 IPv4 `127.0.0.1`，`/health` 返回纯 JSON 而非网页，看不到界面属正常。

**五道安全闸门**（缺一不可，否则自动刷新会把主力配置洗掉）：
1. **范围隔离**：`is_auto_manageable()` 只圈定 URL 指向 Kilo / 本地桥接的免 key 池；
   自有 key 模型（智谱 / 书生，`PROTECTED_VENDORS`）、付费与自建模型**永不自动增删**。
   这同时修掉了 `--pick` / `--auto` 的历史高危 bug：它们曾把加密 key 的书生 3 档 +
   智谱 2 档全部当「未入选」删掉。
2. **两轮实测**：每模型连测 `--sync-rounds` 轮（默认 2）非流式 JSON + 双工具调用，
   任一轮 429/503/EMPTY 即否决；评分取最慢一轮，防偶发快采样。
   （不采用流式首字 `bench_one`：Kilo 拥挤时频繁返回 EMPTY，实测误杀率过高。）
3. **留任优先 + 提速门槛**：已装且两轮健康者留任，新候选须快至少 `--sync-gain`
   （默认 1.0s）才能顶替，避免每次都因 0.2s 抖动反复改配置。
4. **目录失败零动作**：扫不到目录、或没有稳定候选时直接退出，绝不删已装模型。
5. **审计与回滚**：目标与现状一致时零写入；有变化才先备份 `models.json`（滚动留 3 份）、
   原子写入并追加 `sync.log`；冷却默认 `--cooldown 6` 小时，状态存
   `~/.workbuddy/.free-llm-sync-state.json`。

2027-01-02 `--sync --dry-run` 基线：Kilo 14 免费档两轮实测 **11/14 通过**
（`liquid/lfm-3-1.7b:free` 1.25s、`nemotron-3-nano-omni-30b-a3b-reasoning:free` 1.58s、
`particle-ai/particle-1:free` 1.74s、`nemotron-3-ultra-550b-a55b:free` 2.22s、
`recursive/flint-v1.1:free` 3.62s；3 个 429/503 被正确否决），受保护 7 个不动，
`models.json` SHA256 未变。**2027-01-02 含 Zen 桥接复测**：自动拉起临时链路，
Kilo 14 + Zen 11 = 25 个候选，两轮实测 13/25 通过，稳定前五为
`upstage/solar-mini-4-5-free` 1.65s、`nemotron-3.5-lightning-free` 1.73s、
`kilo-auto/free` 1.89s、`nemotron-3.5-super-vl-free` 1.96s、
`liquid/lfm-3-1.7b:free` 2.22s；429/502/无工具调用均正确否决，退出后端口无 LISTENING、
无 `opencode`/`zen_bridge` 进程、临时日志已删。

**2027-01-02 正式写入（已结束观察期）**：去掉 `--dry-run` 实跑 `--sync`，25 个候选中
19/25 通过两轮实测，写入 5 个稳定 Kilo 免 key 档（`kilo-auto/free` 2.01s、
`liquid/lfm-3-1.7b:free` 1.81s、`particle-ai/particle-1:free` 1.79s、
`nvidia/nemotron-3-ultra-550b-a55b:free` 1.89s、`recursive/flint-v1.1:free` 2.80s；
本轮最快的 5 个都来自 Kilo，Zen 未进前五）；受保护 7 个原样保留，`models.json` 共 12 个，
已自动备份并追加 `sync.log`。桥接常驻在线，经 `127.0.0.1:8787` 实测
`flint-v1.1-free` 2.8s 返回 OK。

### ⚠️ Zen 免费模型：两类 403 必须区分（2026-10-16 实测）

Zen 免费模型**不能直连调用**，但 403 有两种完全不同的含义，混淆就会把「根本用不了」
误报成「可用」：

| 403 文案 | 判定 | 含义 |
|---|---|---|
| `This model is not available in your country` | **GEO 地区封锁** | **客户端内也不可用**，对大陆用户等于没有 |
| `free tier can only be used from within OpenCode` | GATED 需客户端 | 仅客户端内调用，客户端内可用，直连 403 属预期 |

判 GEO 必须放在判 403 之前（两条文案都含 403）。GEO 不计入「可用」数；
若全部免费模型都被封锁，`probe_opencode_zen()` 返回 `GEO_BLOCKED`。

2026-10-16 实测：Zen 共 86 个模型、11 个免费（10 个 `-free` 后缀 + `big-pickle`），
其中 **8 个需客户端、3 个地区封锁**（`cat-jam-free`、`muse-spark-1.2/1.3-contributor-free`）。
2027-01-01 目录复核：144 个模型、11 个免费（`big-pickle` + `mimo-v2.6-flash-free` +
`deepseek-v4.1-flash-free` + `iceman-free` + `nemotron-3.5-super-vl-free` + `jev-1.13-free` +
`nemotron-3.5-lightning-free` + `hy4-flash-free` + `muse-ember-1.1-free` + `flint-v1.1-free` +
`crux-alpha-free`）；12-22 经桥接实测 10 个可用，仅 `jev-1.13-free` 上游 502。
  2027-01-02 全量双 tool_use 复核：9/11 可用——`deepseek-v4.1-flash-free` 2.0s、
  `nemotron-3.5-lightning-free` 2.5s、`mimo-v2.6-flash-free` 3.0s、
  `nemotron-3.5-super-vl-free` 3.4s、`crux-alpha-free` 3.8s、`hy4-flash-free` 4.2s、
  `flint-v1.1-free` 6.3s（较 12-22 的 2.3s 明显变慢）、`big-pickle` 12.0s、`iceman-free` 20.4s；
  `muse-ember-1.1-free` 返回 200 但空正文/0 工具，`jev-1.13-free` 上游 502。

- 免费名单会变动，**以 `--report` 的 `[3]` 段实测为准**，别信文档里的历史名单。
- 客户端内验证：`opencode run -m opencode/<model> "ping"`。
  2027-01-02 实测 **11s 成功返回 OK**（此前 150s 无输出的挂死未复现）。
  但历史上出现过挂死，**仍不建议塞进定时任务**；人工测完记得停掉
  `zen_bridge:8787` + `opencode serve:41234`，保持「点切换器才拉起」的设定。

```bash
python scripts/install_free_llms.py --watch --watch-interval 1800
python scripts/install_free_llms.py --watch --watch-rounds 3 --watch-interval 3600
```

状态持久化在 `~/.workbuddy/free_llm_watch_state.json`；变化写 `~/.workbuddy/free_llm_watch.log`。

### 场景 F：用户要清理

```bash
python scripts/install_free_llms.py --uninstall
```

只移除本脚本添加的（按 `vendor` 识别），保留用户自己的模型。

## 其他命令

```bash
python scripts/install_free_llms.py --list                # 列出已配置的模型
python scripts/install_free_llms.py --dry-run             # 只看要做什么，不写文件
python scripts/install_free_llms.py --force               # 覆盖同 id 的现有配置
python scripts/install_free_llms.py --zhipu-key KEY       # 安装智谱 GLM 梯队
python scripts/install_free_llms.py --discovery-key KEY   # 安装书生 Discovery 免费 512K 梯队
python scripts/install_free_llms.py --deepseek-key sk-xxx # 顺便加 DeepSeek（付费！）
python scripts/install_free_llms.py --models /path/to/models.json
python scripts/install_free_llms.py --watch --watch-log /path/to/watch.log
```

## 监控相关参数

| 参数 | 默认 | 说明 |
|---|---|---|
| `--watch` | 关 | 开启定期探测模式 |
| `--watch-interval` | `1800`（秒） | 两轮之间的间隔 |
| `--watch-rounds` | 无限 | 跑够 N 轮后自动退出 |
| `--watch-gap` | `2.0`（秒） | 同轮内模型间的请求间隔 |
| `--watch-log` | `~/.workbuddy/free_llm_watch.log` | 变化日志路径 |

## 关键实现细节

- **配置文件位置**：`~/.workbuddy/models.json`（脚本自动探测，也支持 `XDG_CONFIG_HOME`）。
- **原子写入**：先写 `.tmp` 再 `os.replace`，避免写一半损坏。
- **每次写入前自动备份**到 `backups/models.json.bak-install-free-<时间戳>`，按 mtime 只留最近 3 份（免费模型换得勤，一天能攒 8 份，留着只会找不到真正要回滚的那份）。
- **网络抖动重试**：SSL 中断等 `NET` 类错误自动重试 2 次（间隔 3s）；429 在工具验证阶段重试 2 次（间隔 8s）。
- **非法 JSON 拒绝写入**：配置损坏时报错退出，不覆盖用户数据。
- **必须带浏览器 UA**：Kilo / Zen 前有 Cloudflare，Python 默认 UA 会被拦。
- **推理模型 token 预算**：verify/probe 对 `supportsReasoning` 模型自动放大 `max_tokens`，避免 reasoning 截断。

## 故障诊断：SSL: UNEXPECTED_EOF_WHILE_READING

报这个错时**先怀疑代理链路，不要先怀疑模型**（2026-10-14 踩坑：误以为模型下架，实测模型完全正常）。
`~/.claude-code-proxy.json` 的 `upstream.proxies` 是**易腐配置**——本地代理端口会随 VPN 客户端
重启/换节点漂移，出现「端口还在监听但对该站 TLS 握手必断」的情况。

**三路对比定位**（一次跑完就知道是哪条链路坏）：

```bash
python - <<'PY'
import json, time, urllib.request
URL='https://api.kilo.ai/api/gateway/v1/chat/completions'
BODY=json.dumps({'model':'recursive/flint-v1.1:free','max_tokens':200,
                 'messages':[{'role':'user','content':'hi'}]}).encode()
def t(label, opener):
    t0=time.time()
    try:
        r=urllib.request.Request(URL,data=BODY,headers={'content-type':'application/json',
                          'Authorization':'Bearer anonymous'})
        with opener.open(r,timeout=45) as resp: resp.read()
        print('%-18s %.1fs OK' % (label,time.time()-t0))
    except Exception as e:
        print('%-18s FAIL %s: %s' % (label,type(e).__name__,str(e)[:70]))
t('direct',   urllib.request.build_opener(urllib.request.ProxyHandler({})))
t('env-proxy',urllib.request.build_opener(urllib.request.ProxyHandler()))
PY
```

再单独试配置里那个代理端口（换成实际端口号），哪条 FAIL 就是哪条的问题。

**修复**：启动时加 `--proxy ""`（强制直连、忽略环境变量、清空 proxies 池）：

```bash
python tools/ccproxy.py --port 3461 \
  --upstream https://api.kilo.ai/api/gateway/v1/chat/completions \
  --model recursive/flint-v1.1:free --key anonymous --proxy ""
```

启动日志会打印 `[ccproxy] upstream route: direct`（或代理列表）确认生效。
VPN 是 TUN 透明模式时直连就等于已走隧道，不需要再套一层本地代理。

## 注意事项（转述给用户时用）

- 免费模型**不适合当生产主力**：额度小，agent 循环一轮要 5-20 次调用。
- 免费池高峰会 429（尤其智谱 glm-4.7-flash）；换 `glm-4-flash` 或书生 `Atria-Dawn` 更稳。
- 国外平台（Groq/Together/HF/Mistral/Google）从国内网络基本不可达或被 CF 拦，且都要自己的 key。
  OpenRouter 同样要 key，已从脚本里移除。当前可靠来源 = **书生 Discovery + 智谱 + 本地 Zen 桥接 + Kilo 免 key（01-02 目录恢复）**。
- 免费池名单平均 2~4 周就会大轮换（2026-11-02 → 12-14 → 12-22 → 2027-01-01 已四度变化），
  建议每两周跑一次 `--report` 并据此刷新本技能的内置清单。
- 免费渠道的数据可能进上游训练集，**不要放密钥、用户数据、生产代码**。
- 政策随时变。`--refresh` / `--probe-foreign` 能查到当前真实情况，但「能列出来」≠「能调用」，仍需 `--verify` 确认。
- 免费模型会突然限流或下线。`--watch` / `--report` 挂后台跑就能第一时间知道。

## 版本记录

- **v1.5.4（2027-01-02）**：文档修正——所有 `curl` 命令改为 `curl.exe`，避免 PowerShell 中 `curl` 作为 `Invoke-WebRequest` 别名不认 `-s` / `--noproxy` 导致「健康检查没反应」的误判；补充 IPv4 绑定与 `/health` 纯 JSON 说明。仅本地，未推远端。
- **v1.5.3（2027-01-02）**：新增 `--bridge-up` 看门狗模式（秒级保活 Zen 桥接，不扫目录不写配置，仅在拉起时追加 `bridge_watchdog.log`），配套 10 分钟 + 登录自启两条 Windows 计划任务命令，解决工具会话 Job Object 回收后台进程导致的桥接掉线。仅本地，未推远端。
- **v1.5.2（2027-01-02）**：`--sync` 默认保留 Zen 桥接常驻（保证写进配置的 Zen 模型随时可用），新增 `--stop-bridge-after` 反向开关、`--keep-bridge` 降为兼容别名；结束观察期去掉 `--dry-run`，正式写入 5 个稳定 Kilo 免 key 档（共 12 个模型，受保护 7 个不动），桥接常驻在线并实测通过。仅本地，未推远端。
- **v1.5.1（2027-01-02）**：`--sync` 纳入 Zen 桥接——新增 `ZenBridgeSession` 按需临时拉起 `opencode serve:41234` + `zen_bridge:8787`，测完逆序全停（支持 `--keep-bridge` 常驻 / `--no-zen` 仅 Kilo），启动失败降级为仅 Kilo；混测默认并发降至 3 以抑制 429。仅本地，未推远端。
- **v1.5.0（2027-01-02）**：新增 `--sync` 无人值守自动刷新闭环（两轮非流式双工具实测、留任优先 + `--sync-gain` 防抖、备份 + `sync.log` + 6h 冷却，支持 `--dry-run` 观察期）；新增 `is_auto_manageable()` / `PROTECTED_VENDORS`，修复 `--pick` / `--auto` 会误删书生 3 档 + 智谱 2 档及加密 key 误判的高危问题。仅本地，未推远端。
- **v1.4.2（2027-01-02）**：Kilo 目录端点恢复（0.69s / 484 模型），修正「长期故障 / 仅兜底」记录；补 14 个 `isFree` 免费档双工具两轮实测（稳定 4 个：`kilo-auto/free`、`flint-v1.1:free`、`beam-contributor`、`nemotron-3-ultra-550b-a55b:free`），记录不带 `:free` 后缀的免费档与瞬时 429/503 抖动。仅更新本地 SKILL.md，未推远端。
- **v1.4.1（2027-01-02）**：修正「`opencode run` 非交互调用必挂死」的过时结论（本次 11s 成功返回 OK，保留不进定时任务的建议）；补 Zen 11 个免费模型全量双 tool_use 实测（9/11 可用）。
- **v1.4.0（2027-01-01）**：跟随免费池大轮换——`FREE_MODELS` 剔除已下架的 `beam-free` 与 404 的 `north-mini-code:free`；新增书生 Discovery 免费 512K 三档（`Atria-Dawn` / `Sage-A1.5-1124` / `Sage-S2.1-Flash`）及 `--discovery-key`；`OWNED_VENDORS` 纳入 `InternLM`；修复 WorkBuddy 加密 `apiKey` dict 导致的 `TypeError`；更新踩坑表与 Zen 皇冠迁移（`zen-flint` / `flint-v1.1-free`）。
- **v1.3.0（2026-10-16）**：Zen 免费通道巡检 + GEO 地区封锁判定。
