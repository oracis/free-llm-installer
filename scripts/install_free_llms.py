#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
一键装好已实测可用的免费 LLM（免注册 / 免 API Key / 支持工具调用）。

背景
----
市面上的「免费模型清单」大多不可信：标 free 的实际要充值、标支持工具调用的实际返回 400、
限流数字全是猜的。本脚本内置的模型是逐个发真实请求（含 function calling）验证过的。

实测结论（2026-10-11 更新）
--------------------------
| 渠道 | 模型 | 工具调用 | 读图 | 备注 |
|---|---|---|---|---|
| Kilo Gateway (免 key) | kilo-auto/free                | ✅ | ❌ | 自动路由，首选 |
| Kilo Gateway (免 key) | nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free | ✅ | ✅ | 免费读图兜底 |
| Kilo Gateway (免 key) | nvidia/nemotron-3-ultra-550b-a55b:free | ✅ | ❌ | 大模型 |
| 智谱 BigModel (需 key·永久免费) | glm-4-flash        | ✅ | ❌ | 日常主力·最稳 |
| 智谱 BigModel (需 key·免费)     | glm-4.7-flash      | ✅ | ❌ | 带推理·高峰易 429 |
| 智谱 BigModel (需 key·免费)     | glm-z1-flash       | ❌ | ❌ | 纯推理(数学/代码)，不输出结构化工具 |
| 智谱 BigModel (需 key·永久免费) | glm-4v-flash       | ❌ | ✅ | 免费读图·无工具 |

⚠️ OpenCode Zen 免费层自 2026-10-11 起封了 API 直连（403 "free tier can only
   be used from within OpenCode"）。现在唯一能用的方式是本地 zen_bridge
   （OpenAI 协议 -> opencode serve），默认监听 127.0.0.1:8787。
   本脚本会自动探测桥接：活着 → Zen 模型标「可直用（经桥接）」并可直接装上；
   没活 → 标「需客户端」，装上也用不了，脚本会明确提示。

关于 deepseek-v4-flash：需要你自己的付费 API Key，不在免密列表里，
可用 `--deepseek-key sk-xxx` 单独添加（注意它是付费的，自动模式易烧钱）。

国外平台探测（--probe-foreign）
-------------------------------
只回答「本机网络能不能通」，**不再拉模型清单**。原因：Groq / Together /
HuggingFace / Mistral / Google 的目录端点一律要 Authorization，免 key 拉不到；
而国内直连这些域名基本被代理或 Cloudflare 拦，拉到了也调不通。
OpenRouter 已整体移除——它的公开清单虽然免 key 可读，但真正调用必须有自己的
API Key，而本机始终无法注册，留着只会输出一堆用不了的模型名。

用法（按顺序挑一条就行）
------------------------
    python install_free_llms.py                  # 装 Kilo 免 key 模型 + 自动验证
    python install_free_llms.py --zhipu-key KEY  # 额外装智谱 GLM 永久免费梯队
    python install_free_llms.py --pick           # 全量测速，只留最优 5 个（推荐）
    python install_free_llms.py --pick --top 3   # 只留 3 个
    python install_free_llms.py --auto           # 轻量巡检：坏了才自动重选（桥接启动时用）
    python install_free_llms.py --auto --repick  # 不管健不健康，强制重选（面板按钮用）
    python install_free_llms.py --discover       # 多源扫描：哪家又出了免费模型
    python install_free_llms.py --bench          # 已装模型测速排名
    python install_free_llms.py --verify         # 只重新验证已装的模型
    python install_free_llms.py --list           # 列出当前已配置的模型
    python install_free_llms.py --report         # 一轮完整体检（验证+测速+扫描）
    python install_free_llms.py --probe-foreign  # 只看国外平台通不通
    python install_free_llms.py --watch          # 定期探测，模型状态一变就报告
    python install_free_llms.py --uninstall      # 移除本脚本添加的模型

模型列表里堆二十个只会挑花眼 —— 用 --pick 一步到位
----------------------------------------------------
--pick 是「决策」命令，两级漏斗：
  第一级  对所有候选各发 1 个流式请求，按首字延迟排序（便宜，能砍掉一半）
  第二级  只对最快的 top×4 个验工具调用（贵，但必须做：免费模型里「快却
          调不动工具」的一抓一把，装进 WorkBuddy 只会让 agent 循环空转）
最后按「首字 + 工具调用」的**综合耗时**取前 N 个写进 models.json，其余托管
模型移出（你原有的付费/自建模型照旧保留），写前自动备份。

只看首字会选错模型：实测 nemotron-3.5-super-vl-free 首字 1.26s 全场第一，
但工具调用要 30.8 秒，装进 WorkBuddy 每轮都卡半分钟。所以排序口径是综合值。

查找与评测：两条流程的分工
--------------------------
「查找」= --discover：Kilo 目录 + Zen 目录 + 本地桥接三源一起扫，跟 models.json
里已有的做差集，直接告诉你「哪些是新的、装没装、装了能不能用」。
一条命令取代原来分散的 --refresh（只管 Kilo）。

「评测」= 两把尺子，别混用：
  · --verify  通不通。发真实请求（对话 + function calling），回答「能不能用」。
              并发默认 3，10 个模型不再串行排队 10 分钟。
  · --bench   快不快。走**流式**请求量三个数：
                TTFT  首字延迟（用户感知的快慢几乎只看它）
                total 总耗时
                cps   字/秒（去掉首字延迟后的吐字速度）
              并发默认 4，输出按首字延迟排名。
              经验口径：首字 < 2s 跟手，2~4s 可接受，> 6s 日常明显卡顿。

watch / report 模式（监控免费模型是否突然失效）
------------------------------------------------
免费模型没有 SLA，随时可能下线。--watch 定期探测并**只在状态变化时报告**：

    python install_free_llms.py --watch
    python install_free_llms.py --watch --watch-interval 600 --watch-rounds 12

省额度设计：每轮对每个模型**只发 1 个请求**（verify 要2 个）。
状态取值 OK / NO_TOOL / RATELIMIT / DOWN / ERROR，
其中「限流」和「不支持工具调用」不算故障。

全程零依赖，只用 Python 标准库。Python 3.7+ 均可。
"""

from __future__ import print_function

import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

# ---------------------------------------------------------------------------
# 内置配置（全部经实测验证）
# ---------------------------------------------------------------------------

KILO_URL = "https://api.kilo.ai/api/gateway/v1/chat/completions"
ZEN_URL = "https://opencode.ai/zen/v1/chat/completions"
ZEN_MODELS_URL = "https://opencode.ai/zen/v1/models"
# OpenCode Zen 目录里免 key 可拉的模型清单；免费模型 = id 以 -free 结尾，外加少数无后缀的 stealth 免费模型
ZEN_STEALTH_FREE = ("big-pickle",)
ZHIPU_URL = "https://open.bigmodel.cn/api/paas/v4/chat/completions"
# 书生 Discovery（上海人工智能实验室）：512K 免费档，2026-12-22 实测 3 档均可用
DISCOVERY_URL = "https://discovery-api.intern-ai.org.cn/v1/chat/completions"
DISCOVERY_KEY = ""
DISCOVERY_REASONING = {
    "defaultEffort": "off",
    "supportedEfforts": ["off", "minimal", "low", "medium", "high"],
}

# Kilo / Zen 前面有 Cloudflare，按 User-Agent 拦截，必须带浏览器 UA
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")

REASONING = {
    "defaultEffort": "medium",
    "supportedEfforts": ["minimal", "low", "medium", "high", "xhigh", "max"],
}

# 智谱 key 由 --zhipu-key 注入；不给 key 则不安装智谱模型
ZHIPU_KEY = ""


def kilo_model(model_id, name, supports_images=False, supports_reasoning=True,
               supports_tool=True):
    """Kilo 网关模型。注意 id 必须是完整串，省略斜杠会导致 401。"""
    return {
        "id": model_id,
        "name": name,
        "vendor": "Kilo Gateway",
        "url": KILO_URL,
        # WorkBuddy >= 5.8.0 会把纯空白 apiKey 判为「未配置」直接禁用；
        # Kilo 又拒绝一切假 key（401 INVALID_TOKEN），但实测接受字面量
        # "anonymous"（200），trim 后非空可过客户端校验。见 SKILL.md 踩坑表。
        "apiKey": "anonymous",
        "supportsToolCall": supports_tool,
        # Kilo 上 kilo-auto/free 实测 image_tokens=0 且空回复，模型接受图片请求
        # 但根本不看，写 true 会得到瞎猜的答案。omni 模型经 base64 图实测可识别。
        "supportsImages": supports_images,
        "supportsReasoning": supports_reasoning,
        "reasoning": dict(REASONING) if supports_reasoning else None,
    }


def zhipu_model(model_id, name, supports_images=False,
                supports_reasoning=False, supports_tool=True):
    """智谱 BigModel 模型（需 API Key，但免费梯队永久免费）。"""
    m = {
        "id": model_id,
        "name": name,
        "vendor": "Zhipu AI",
        "url": ZHIPU_URL,
        "apiKey": ZHIPU_KEY,
        "supportsToolCall": supports_tool,
        "supportsImages": supports_images,
        "supportsReasoning": supports_reasoning,
    }
    if supports_reasoning:
        m["reasoning"] = dict(REASONING)
    return m


def discovery_model(model_id, name, supports_images=False):
    """书生 Discovery 免费档（512K，共享 key，由 --discovery-key 或从 models.json 读回）。"""
    return {
        "id": model_id,
        "name": name,
        "vendor": "InternLM",
        "url": DISCOVERY_URL,
        "apiKey": DISCOVERY_KEY,
        "maxInputTokens": 512000,
        "maxOutputTokens": 32000,
        "supportsToolCall": True,
        "supportsImages": supports_images,
        "supportsReasoning": True,
        "reasoning": dict(DISCOVERY_REASONING),
        "compat": {"thinkingFormat": "qwen-chat-template"},
        "thinkingLevelMap": {
            "off": "off", "minimal": "minimal", "low": "low",
            "medium": "medium", "high": "high",
        },
    }


def zen_model(model_id, name=None, bridge_base=""):
    """OpenCode Zen 免费模型——默认指向**本地桥接**，不指向 Zen 官方域名。

    Zen 免费层直连必 403（free tier can only be used from within OpenCode），
    所以 url 必须写成 127.0.0.1:8787/v1/chat/completions，由 zen_bridge 翻译成
    opencode serve 的会话调用。桥接没跑起来时这个模型连不上，--discover 会提示。
    """
    base = (bridge_base or BRIDGE_HOSTS[0]).rstrip("/")
    return {
        "id": model_id,
        "name": name or ("%s (Zen·桥接)" % model_id.replace("-free", "")),
        "vendor": "OpenCode Zen",
        "url": base + "/v1/chat/completions",
        # 桥接不校验 key，但 WorkBuddy >= 5.8.0 会把空 apiKey 判为未配置。
        "apiKey": "sk-local",
        "supportsToolCall": True,
        "supportsImages": False,
        "supportsReasoning": False,
    }


# 默认安装的免费模型基线（2027-01-01 复核）
# 当前可靠梯队 = 智谱 GLM（永久免费·最快）+ 书生 Discovery（512K·免费·3 档，
# 在 build_targets() 中按 --discovery-key / models.json 读回 key 后注入）。
FREE_MODELS = [
    zhipu_model("glm-4-flash", "GLM-4-Flash (智谱·永久免费·综合最快)"),
    zhipu_model("glm-4v-flash", "GLM-4V-Flash (智谱·免费读图)",
                supports_images=True, supports_tool=False),
    # 已剔除（2026-12-22 / 2027-01-01 实测）：
    #   reflection/beam-free —— 已从 Zen 全量目录彻底下架（12-14 确认）
    #   cohere/north-mini-code:free —— HTTP 404 model does not exist（12-22 已删）
    # 备选池（Kilo 目录端点 12-22、1-1 连续超时，不进默认清单，--discover 扫到才纳入）：
    #   recursive/flint-v1.1:free、nvidia/nemotron-3.5-super-vl:free、
    #   nvidia/nemotron-3.5-lightning:free（12-14 实测可用）
    # Zen 免费模型走本地桥接 8787 + opencode serve，见 --discover / zen_bridge。
]

# 本地 zen 桥接的候选地址（8788 是常用备用端口）
BRIDGE_HOSTS = ("http://127.0.0.1:8787", "http://127.0.0.1:8788")

# 仅用于识别归属（verify / bench / watch / uninstall 的默认范围）
OWNED_VENDORS = ("Kilo Gateway", "OpenCode Zen", "Zhipu AI", "InternLM")
# 手工经桥接装进来的 Zen 模型，vendor 常被写成 opencode，也算本体系
OWNED_VENDOR_ALIAS = ("opencode", "zen")

# 自有 key / 付费 / 本地模型：绝不参与 --pick / --auto / --sync 的自动增删。
# 这些条目要么带用户自己的密钥（WorkBuddy 会存成加密 dict，脚本无法直连解密），
# 要么是付费/本地服务；自动重选若把它们当「未入选」删掉，会直接破坏用户主力配置。
PROTECTED_VENDORS = ("Zhipu AI", "InternLM")


def is_managed(m):
    """这个条目是不是「本脚本体系内」的模型。

    除 vendor 外还看 URL：指向本地桥接（8787/8788）的一律算——因为 Zen 免费
    模型只能走桥接，手工加的条目 vendor 五花八门，只比 vendor 会漏掉一批，
    导致 --verify / --bench 明明装了却报「没有可测的模型」。
    """
    if not isinstance(m, dict):
        return False
    if m.get("vendor") in OWNED_VENDORS:
        return True
    if str(m.get("vendor") or "").strip().lower() in OWNED_VENDOR_ALIAS:
        return True
    url = str(m.get("url") or "")
    return any(h.split("//")[-1] in url for h in BRIDGE_HOSTS)


def is_auto_manageable(m):
    """是否属于「可只凭网关目录动态增删」的免 key 池（Kilo / 本地 Zen 桥接）。

    与 is_managed() 的区别：is_managed 用于识别「本体系装过的」，包含需 key 的
    智谱/书生；is_auto_manageable 只圈定自动扫描可安全替换的那部分。带加密 key
    的自有模型不在此列，因此自动巡检不会把「解不开 key」误判成「模型挂了」，
    更不会在重选时把它们当作未入选删掉。
    """
    if not isinstance(m, dict):
        return False
    url = str(m.get("url") or "")
    return "api.kilo.ai" in url or any(
        h.split("//")[-1] in url for h in BRIDGE_HOSTS)


DEFAULT_MODELS_PATH = os.path.join(
    os.path.expanduser("~"), ".workbuddy", "models.json"
)

TOOLS = [{
    "type": "function",
    "function": {
        "name": "get_weather",
        "description": "Get current weather for a city",
        "parameters": {
            "type": "object",
            "properties": {"city": {"type": "string"}},
            "required": ["city"],
        },
    },
}]


# ---------------------------------------------------------------------------
# 工具函数
# ---------------------------------------------------------------------------

def eprint(*a):
    print(*a, file=sys.stderr)


def find_models_path():
    """定位 models.json。macOS/Linux 下 WorkBuddy 可能用 ~/.config。"""
    candidates = [DEFAULT_MODELS_PATH]
    xdg = os.environ.get("XDG_CONFIG_HOME") or os.path.join(
        os.path.expanduser("~"), ".config")
    candidates.append(os.path.join(xdg, "workbuddy", "models.json"))
    for p in candidates:
        if os.path.isfile(p):
            return p
    return DEFAULT_MODELS_PATH


def load_models(path):
    if not os.path.isfile(path):
        return []
    with open(path, "r", encoding="utf-8") as f:
        raw = f.read().strip()
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except ValueError as e:
        raise SystemExit(
            "[x] %s 不是合法 JSON：%s\n"
            "    拒绝写入以免破坏你的配置。请先手动修复该文件，\n"
            "    或把它改名备份后重试（例如 models.json.bak）。"
            % (path, e)
        )
    if isinstance(data, dict):
        if isinstance(data.get("models"), list):
            data = data["models"]
        else:
            vals = list(data.values())
            if vals and all(isinstance(v, dict) for v in vals):
                conv = []
                for k, v in data.items():
                    mm = dict(v)
                    mm.setdefault("id", k)
                    conv.append(mm)
                data = conv
            else:
                raise SystemExit(
                    "[x] %s 的结构无法识别。拒绝写入，请手动检查。" % path)
    if not isinstance(data, list):
        raise SystemExit("[x] %s 的结构不是数组，无法解析" % path)
    return [m for m in data if isinstance(m, dict)]


def save_models(path, models):
    """原子写入，避免写一半损坏配置。"""
    d = os.path.dirname(path)
    if d and not os.path.isdir(d):
        os.makedirs(d)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(models, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, path)


MAX_BACKUPS = 3          # models.json 备份只留最最近几份，多了没意义


def prune_backups(bdir, keep=MAX_BACKUPS):
    """只留最近的 keep 份 models.json 备份，其余删掉。

    免费模型三天两头重选，每次一份备份会堆成几十个（实测一天就 8 个），
    真正有用的只有「改坏之前那一份」，留太多反而找不到。所以按 mtime
    排序，超出的直接删。
    """
    if not os.path.isdir(bdir):
        return 0
    items = []
    for fn in os.listdir(bdir):
        if not fn.startswith("models.json.bak-"):
            continue
        p = os.path.join(bdir, fn)
        try:
            items.append((os.path.getmtime(p), p))
        except OSError:
            continue
    items.sort(reverse=True)
    removed = 0
    for _, p in items[keep:]:
        try:
            os.remove(p)
            removed += 1
        except OSError:
            pass
    return removed


def backup(path):
    bdir = os.path.join(os.path.dirname(path), "backups")
    if not os.path.isdir(bdir):
        os.makedirs(bdir)
    ts = time.strftime("%Y%m%d-%H%M%S")
    dst = os.path.join(bdir, "models.json.bak-install-free-%s" % ts)
    if os.path.isfile(path):
        with open(path, "rb") as a, open(dst, "wb") as b:
            b.write(a.read())
        prune_backups(bdir)
        return dst
    return None


def _post(url, key, payload, timeout):
    """实际发一次 POST，返回 (状态, 数据或错误串)。"""
    headers = {"Content-Type": "application/json", "User-Agent": UA}
    if key:
        if not isinstance(key, str):
            # WorkBuddy >=5.8 会把 apiKey 存成 {"$wbEncrypted":...} 加密对象；
            # 脚本绕过宿主直连网关，拿不到明文，别让它抛 TypeError。
            return "FAIL", ("apiKey 是 WorkBuddy 加密对象，无法直连验证；"
                            "请用 --zhipu-key/--discovery-key 传明文，或在 WorkBuddy 内测试")
        headers["Authorization"] = "Bearer " + key
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode("utf-8"), headers=headers)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        resp = opener.open(req, timeout=timeout)
        return "OK", json.loads(resp.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        if e.code == 429:
            return "RATELIMIT", "429 限流（免费池高峰）"
        try:
            msg = json.loads(body).get("error", {}).get("message", body)[:150]
        except Exception:
            msg = body[:150]
        return "FAIL", "HTTP%s %s" % (e.code, msg)
    except socket.timeout:
        return "FAIL", "超时（%ds 无响应）" % timeout
    except Exception as e:
        return "NET", "%s: %s" % (type(e).__name__, str(e)[:110])


def post_retry(url, key, payload, timeout=60, net_retries=2):
    """带网络抖动重试的 POST。"""
    st, data = _post(url, key, payload, timeout)
    tries = 0
    while st == "NET" and tries < net_retries:
        tries += 1
        time.sleep(3)
        st, data = _post(url, key, payload, timeout)
    return st, data


def call(url, key, payload, timeout=60):
    """发一次普通对话请求，返回 (状态, 详情)。"""
    st, data = post_retry(url, key, payload, timeout)
    if st != "OK":
        return st, data
    if isinstance(data, str):
        return "FAIL", data
    if "error" in data:
        msg = data["error"]
        if isinstance(msg, dict):
            msg = msg.get("message", json.dumps(msg)[:120])
        return "FAIL", str(msg)[:150]
    if not (data.get("choices") or []):
        return "FAIL", "响应无 choices（结构异常）"
    cost = data.get("cost", "?")
    txt = ((data["choices"][0].get("message") or {}).get("content") or "")[:20]
    return "OK", "cost=%s 回=%r" % (cost, txt)


def has_tool_call(data):
    calls = ((data.get("choices") or [{}])[0].get("message") or {}).get("tool_calls") or []
    return any(c.get("function", {}).get("name") == "get_weather" for c in calls)


def tool_call_detail(data):
    calls = ((data.get("choices") or [{}])[0].get("message") or {}).get("tool_calls") or []
    if calls:
        return "cost=%s args=%s" % (data.get("cost", "?"),
                                    calls[0]["function"].get("arguments", "")[:24])
    return "cost=%s 但未调工具" % data.get("cost", "?")


def call_tools(url, key, payload, timeout=60):
    """发带工具的请求，返回 (状态, 详情, 是否命中 tool_call)。"""
    st, data = post_retry(url, key, payload, timeout)
    if st != "OK":
        return st, data, False
    if isinstance(data, str):
        return "FAIL", data, False
    if "error" in data:
        msg = data["error"]
        if isinstance(msg, dict):
            msg = msg.get("message", json.dumps(msg)[:120])
        return "FAIL", str(msg)[:150], False
    if not (data.get("choices") or []):
        return "FAIL", "响应无 choices", False
    hit = has_tool_call(data)
    return ("OK" if hit else "FAIL"), tool_call_detail(data), hit


def verify_model(m, retries=2):
    """验证单个模型：纯对话能通 + (若声称支持工具) 工具调用能命中。

    对明确标记 supportsToolCall=false 的模型（如 glm-z1-flash / glm-4v-flash）
    只验证对话可用，不要求工具调用。
    """
    url = m.get("url")
    key = m.get("apiKey", "")
    mid = m.get("id")
    needs_tool = m.get("supportsToolCall", True)

    # 1) 纯对话
    st, det = call(url, key, {
        "model": mid,
        "messages": [{"role": "user", "content": "只回答：好"}],
        "max_tokens": 40,
    })
    if st == "RATELIMIT":
        return False, "对话被限流（429），稍后重试"
    if st != "OK":
        return False, "对话失败：%s" % det

    # 2) 工具调用（仅当模型声称支持时）
    if not needs_tool:
        return True, "对话OK（不要求工具调用）"
    payload = {
        "model": mid,
        "messages": [{"role": "user", "content": "北京天气？用get_weather 工具查"}],
        "tools": TOOLS,
        # 推理模型会先吐 reasoning 吃 token，给足避免截断成无 choices
        "max_tokens": 600,
    }
    st, det, hit = call_tools(url, key, payload)
    tries = 0
    while st == "RATELIMIT" and tries < retries:
        tries += 1
        time.sleep(8)
        st, det, hit = call_tools(url, key, payload)
    if st == "RATELIMIT":
        return False, "工具调用持续被限流（429）"
    if not hit:
        return False, "对话通但工具调用失败：%s" % det
    return True, det


def probe_once(m):
    """单请求探测（省额度版）。

    只发**一个带 tools 的请求**，一次同时判定三件事：
      · 能不能连通（对话可用）
      · 支不支持 function calling（tool_calls 是否命中）
      · 模型是否仍可用

    对明确不支持工具的模型（supportsToolCall=false），未命中工具也判 OK。
    返回 (状态, 详情)，状态取值：OK / NO_TOOL / RATELIMIT / DOWN / ERROR
    """
    needs_tool = m.get("supportsToolCall", True)
    payload = {
        "model": m.get("id"),
        "messages": [{"role": "user", "content": "北京天气？用get_weather 工具查"}],
        "tools": TOOLS,
        # 推理模型给足 token，避免 reasoning 截断
        "max_tokens": 400 if m.get("supportsReasoning") else 200,
    }
    st, det, hit = call_tools(m.get("url"), m.get("apiKey", ""), payload)
    if st == "RATELIMIT":
        return "RATELIMIT", "429 限流"
    if st != "OK":
        low = det.lower()
        if "404" in det or "not found" in low or "unavailable" in low \
                or "not exist" in low or "deprecated" in low:
            return "DOWN", det[:80]
        if "401" in det or "auth" in low:
            return "ERROR", "鉴权失败：%s" % det[:70]
        return "ERROR", det[:80]
    if not hit and needs_tool:
        return "NO_TOOL", det[:70]
    return "OK", det


# ---------------------------------------------------------------------------
# 速度评测（--bench）
# ---------------------------------------------------------------------------
#
# 为什么单列一块：verify 只回答「通不通」，不回答「快不快」。而免费模型之间
# 首字延迟能差 5 倍（实测 space-bunny 1.8s vs mimo 9.3s），挑模型时这个数字
# 比 OK/FAIL 更有用。以前每次要比速度都得临时写脚本，现在固化在这里。
#
# 三个指标：
#   TTFT  首字延迟 = 发请求 -> 第一个非空文本块。用户感知的「跟手不跟手」
#         主要看它；也是判断模型是不是卡死最灵敏的信号（卡住的没有 TTFT）。
#   total 总耗时 = 拿到完整回答的时间。
#   cps   字/秒 = 去掉首字延迟后的有效吞吐，用来区分「首字快但吐字慢」。
#
# 必须走 stream=True 才量得到 TTFT；非流式只能看到总耗时，把两种模型的
# 差异抹平，排名会失真。

BENCH_PROMPT = "用两句话说明 HTTP 缓存的作用。直接回答，不要复述题目。"


def _post_stream(url, key, payload, timeout=90):
    """流式 POST，返回 (状态, ttft秒, 总耗时秒, 文本, 错误串)。

    SSE 逐行读，只认 `data:` 开头的行，累积 choices[0].delta.content。
    桥接和 Kilo 都是标准 OpenAI 流式格式，同一套解析即可。
    """
    headers = {"Content-Type": "application/json", "User-Agent": UA,
               "Accept": "text/event-stream"}
    if key:
        headers["Authorization"] = "Bearer " + key
    body = dict(payload)
    body["stream"] = True
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"),
                                 headers=headers)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    t0 = time.time()
    try:
        resp = opener.open(req, timeout=timeout)
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")[:200]
        if e.code == 429:
            return "RATELIMIT", None, time.time() - t0, "", "429 限流"
        return "FAIL", None, time.time() - t0, "", "HTTP%s %s" % (e.code, raw[:110])
    except socket.timeout:
        return "FAIL", None, time.time() - t0, "", "连接超时（%ds）" % timeout
    except Exception as e:
        return "NET", None, time.time() - t0, "", "%s: %s" % (type(e).__name__,
                                                             str(e)[:100])

    ttft = None
    buf = []
    try:
        for raw in resp:
            line = raw.decode("utf-8", "replace").strip()
            if not line or line.startswith(":") or not line.startswith("data:"):
                continue
            chunk = line[5:].strip()
            if chunk == "[DONE]":
                break
            try:
                obj = json.loads(chunk)
            except ValueError:
                continue
            err = obj.get("error")
            if err:
                msg = err.get("message") if isinstance(err, dict) else str(err)
                return "FAIL", ttft, time.time() - t0, "".join(buf), str(msg)[:110]
            piece = ((obj.get("choices") or [{}])[0].get("delta") or {}).get("content") or ""
            if piece:
                if ttft is None:
                    ttft = time.time() - t0
                buf.append(piece)
    except socket.timeout:
        return "FAIL", ttft, time.time() - t0, "".join(buf), "流式读取超时"
    except Exception as e:
        return "NET", ttft, time.time() - t0, "".join(buf), "%s: %s" % (
            type(e).__name__, str(e)[:90])

    total = time.time() - t0
    text = "".join(buf)
    if not text:
        # 没有文本 = 推理 token 吃光额度 / 模型实际没响应。不是「慢」，是坏的。
        return "EMPTY", ttft, total, "", "%.1fs 内无任何文本输出" % total
    return "OK", ttft, total, text, ""


def bench_one(m, timeout=90, tool=False):
    """测一个模型的速度。返回 dict（不含任何异常抛出，失败也带状态）。"""
    mid = m.get("id")
    url = m.get("url")
    key = m.get("apiKey", "") or ""
    payload = {
        "model": mid,
        "messages": [{"role": "user", "content": BENCH_PROMPT}],
        "max_tokens": 220,
    }
    st, ttft, total, text, err = _post_stream(url, key, payload, timeout=timeout)
    r = {"model": mid, "name": m.get("name") or mid,
         "vendor": m.get("vendor") or "", "status": st, "ok": st == "OK",
         "ttft": ttft, "total": total, "chars": len(text),
         "cps": None, "sample": "", "err": err, "tool": None}
    if st == "OK":
        gen = max(0.001, total - (ttft or 0))
        r["cps"] = len(text) / gen
        r["sample"] = text[:38].replace("\n", " ")
    if tool and m.get("supportsToolCall", True):
        p2 = {"model": mid,
              "messages": [{"role": "user", "content": "北京天气？用 get_weather 工具查"}],
              "tools": TOOLS, "max_tokens": 600}
        t0 = time.time()
        tst, tdet, hit = call_tools(url, key, p2, timeout=timeout)
        r["tool"] = {"ms": int((time.time() - t0) * 1000), "ok": bool(hit),
                     "detail": tdet[:60]}
    return r


def tool_probe(m, timeout=120):
    """只测工具调用是否命中，返回 (是否命中, 毫秒, 详情)。"""
    p = {"model": m.get("id"),
         "messages": [{"role": "user", "content": "北京天气？用 get_weather 工具查"}],
         "tools": TOOLS, "max_tokens": 600}
    t0 = time.time()
    st, det, hit = call_tools(m.get("url"), m.get("apiKey", ""), p, timeout=timeout)
    return bool(hit), int((time.time() - t0) * 1000), det[:60]


# ---------------------------------------------------------------------------
# 自动巡检（--auto）：桥接启动时调用，只在「真的坏了」时才重选
# ---------------------------------------------------------------------------

AUTO_STATE = os.path.join(os.path.expanduser("~"), ".workbuddy",
                          "free_llm_auto_state.json")


def _load_auto_state():
    try:
        with open(AUTO_STATE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _save_auto_state(st):
    try:
        os.makedirs(os.path.dirname(AUTO_STATE), exist_ok=True)
        with open(AUTO_STATE, "w", encoding="utf-8") as f:
            json.dump(st, f, ensure_ascii=False, indent=1)
    except Exception:
        pass


def cmd_auto(args):
    """巡检已装的 N 个免费模型，掉队了才重新选。

    为什么不是「启动就全量重选」：全量要扫 20+ 个候选、跑 1~2 分钟，
    而桥接每次被拉起都跑一遍会明显拖慢启动，还会频繁改 models.json
    （WorkBuddy 要重启才读新配置，改动太勤等于永远在重启）。所以这里
    只花 ~8 秒测当前这几个，没问题就什么都不做。

    触发重选的三条（任一成立）：
      1. 「能对话且能调工具」的不足 N 个
      2. 能用的里面最慢那个，首字延迟超过 --slow-ttft（默认 8s）
      3. --force

    冷却：默认 6 小时内不重复全量重选；但「一个都不能用」时无视冷却
    （全废了还不救，配置就彻底僵死了）。
    """
    path = args.models
    top = max(1, getattr(args, "top", None) or 5)
    slow = getattr(args, "slow_ttft", 8.0)
    cooldown = getattr(args, "cooldown", 6.0)
    jobs = max(1, min(8, getattr(args, "bench_jobs", 6) or 6))
    timeout = getattr(args, "bench_timeout", 90)

    models = [m for m in load_models(path) if is_auto_manageable(m)]
    if not models:
        print("[auto] 配置里没有可自动管理的免 key 模型，直接全量选（自有 key 模型不受影响）。")
        rc = cmd_pick(args)
        if rc == 0:
            st = _load_auto_state()
            st.update({"last_pick_ts": time.time(), "last_reason": "首次安装"})
            _save_auto_state(st)
        return rc

    # 巡检本身也要发 10 个请求（5 个模型 × 对话+工具）。桥接被反复拉起时
    # （切模型、重启客户端）如果每次都全测，等于自己刷自己，反而更容易被
    # 限流。所以给巡检也加一道最小间隔，默认 20 分钟。
    min_iv = getattr(args, "min_interval", 20.0)
    st0 = _load_auto_state()
    since = (time.time() - st0.get("last_check_ts", 0)) / 60.0
    if (since < min_iv) and not (getattr(args, "force", False)
                                 or getattr(args, "repick", False)):
        print("[auto] 距上次巡检 %.0f 分钟（最小间隔 %g），跳过。"
              % (since, min_iv))
        print("[auto] 想立刻测：加 --force")
        return 0

    print("[auto] 巡检 %d 个已装模型（慢阈值 %.1fs）…" % (len(models), slow))
    by_id = {m.get("id"): m for m in models}
    results = []
    with ThreadPoolExecutor(max_workers=jobs) as ex:
        futs = {ex.submit(bench_one, m, timeout, False): m for m in models}
        for f in as_completed(futs):
            try:
                results.append(f.result())
            except Exception as e:
                m = futs[f]
                results.append({"model": m.get("id"), "ok": False,
                                "status": "ERROR", "ttft": None,
                                "err": str(e)[:50]})

    # 免费池的限流是瞬时的，单次失败不能当判据 —— 实测刚跑完一轮全量测速
    # 马上再测，就有一个模型超时；直接据此重选会白跑 1 分半还改配置。
    # 所以失败的再补测一次，两次都挂才算真挂。
    for i, r in enumerate(results):
        if r["ok"]:
            continue
        m = by_id.get(r["model"])
        if not m:
            continue
        try:
            r2 = bench_one(m, timeout, False)
        except Exception:
            continue
        if r2.get("ok"):
            print("[auto] %s 首次失败（%s），重试通过"
                  % (r["model"], r.get("status") or r.get("err")))
            results[i] = r2

    alive = [r for r in results if r["ok"]]
    tool_ok = {}
    if alive:
        with ThreadPoolExecutor(max_workers=jobs) as ex:
            futs = {ex.submit(tool_probe,
                              {"id": r["model"],
                               "url": by_id[r["model"]].get("url"),
                               "apiKey": by_id[r["model"]].get("apiKey", "")},
                              timeout): r
                    for r in alive}
            for f in as_completed(futs):
                r = futs[f]
                try:
                    hit, ms, _det = f.result()
                except Exception:
                    hit, ms = False, 0
                tool_ok[r["model"]] = (hit, ms)

        # 工具调用同样重试一次，理由同上
        for r in alive:
            if tool_ok.get(r["model"], (False, 0))[0]:
                continue
            try:
                hit, ms, _det = tool_probe(
                    {"id": r["model"],
                     "url": by_id[r["model"]].get("url"),
                     "apiKey": by_id[r["model"]].get("apiKey", "")}, timeout)
            except Exception:
                continue
            if hit:
                print("[auto] %s 工具调用首次失败，重试通过" % r["model"])
                tool_ok[r["model"]] = (hit, ms)

    usable = [r for r in alive if tool_ok.get(r["model"], (False, 0))[0]]
    dead = [r["model"] for r in results if not r["ok"]]
    no_tool = [r["model"] for r in alive if not tool_ok.get(r["model"], (False, 0))[0]]
    for r in usable:
        r["score"] = (r.get("ttft") or 0) + (tool_ok[r["model"]][1] / 1000.0)
    slowest = max(usable, key=lambda r: r["ttft"]) if usable else None

    print("[auto] 可用 %d/%d：%s" % (
        len(usable), len(models),
        "、".join("%s(%.1fs/%.1fs)" % (r["model"], r["ttft"], r["score"])
                 for r in sorted(usable, key=lambda x: x["score"])) or "无"))
    if dead:
        print("[auto] 连不上：%s" % "、".join(str(x) for x in dead))
    if no_tool:
        print("[auto] 调不动工具：%s" % "、".join(str(x) for x in no_tool))

    # 先落巡检时间：不管后面是否触发重选，这轮都算测过了
    st0.update({"last_check_ts": time.time(), "last_check_usable": len(usable),
                "last_check_models": [r["model"] for r in usable]})
    _save_auto_state(st0)

    reasons = []
    if len(usable) < top:
        reasons.append("可用只有 %d 个（要 %d 个）" % (len(usable), top))
    if slowest and slowest["ttft"] > slow:
        reasons.append("%s 首字 %.1fs 超过 %.1fs"
                       % (slowest["model"], slowest["ttft"], slow))
    # --force 只用来「跳过巡检间隔」，不改变健康判定；--repick 才是无条件重选
    if getattr(args, "repick", False):
        reasons.append("--repick 强制重选")

    if not reasons:
        print("[auto] 全部健康，配置不动。")
        return 0

    st = _load_auto_state()
    last = st.get("last_pick_ts", 0)
    cooling = (time.time() - last) < cooldown * 3600
    if cooling and usable and not (getattr(args, "force", False)
                                   or getattr(args, "repick", False)):
        left = (cooldown * 3600 - (time.time() - last)) / 3600.0
        print("[auto] 该重选了（%s），但距上次不足 %gh（还剩 %.1fh）。"
              % ("；".join(reasons), cooldown, left))
        print("[auto] 要立刻执行：加 --force，或手动 --pick")
        return 0

    print("[auto] 触发重选：%s" % "；".join(reasons))
    rc = cmd_pick(args)
    if rc == 0:
        st = _load_auto_state()
        st.update({"last_pick_ts": time.time(),
                   "last_reason": "；".join(reasons),
                   "last_usable": len(usable)})
        _save_auto_state(st)
        print("[auto] 已更新配置（WorkBuddy 需重启才读到新模型列表）")
    return rc


def cmd_pick(args):
    """测速 -> 工具调用验证 -> 只保留「最快且能调工具」的 N 个（默认 5）。

    两级漏斗，故意这么设计：免费模型里「快但不能调工具」的一抓一把，装进
    WorkBuddy 只会让 agent 循环空转，所以第一级用 1 个流式请求给全部候选
    排序（便宜），第二级只对决赛选手发工具请求（贵），把废的剔掉。
    模型列表里堆二十个只会挑花眼，5 个够用。

    --top N 可改数量，--dry-run 只看不写。
    """
    path = args.models
    top = max(1, args.top or 5)
    existing = load_models(path)

    print("=" * 74)
    print("挑最优 %d 个免费模型（%s）" % (top, time.strftime("%Y-%m-%d %H:%M:%S")))
    print("=" * 74)

    cands, notes, (base, info), sources_ok = _scan_sources()
    for name, txt in notes:
        print("  [%-4s] %s" % (name, txt))
    if not cands:
        print("\n没有候选，检查网络后重试。")
        return 1
    miss = [k for k, v in sources_ok.items() if not v]
    if miss:
        print("\n  ⚠ %s 本轮扫不到，只在可用来源里选 —— 结果不保证全局最优。"
              % "、".join(miss))
        print("    已装的%s 模型会原样保留，不会被当成「更慢」删掉。" % "、".join(miss))

    seen, uniq = set(), []
    for c in cands:
        if c["id"] in seen:
            continue
        seen.add(c["id"])
        uniq.append(c)
    by_id = {c["id"]: c for c in uniq}
    jobs = max(1, min(8, args.bench_jobs or 6))

    print("\n[1/3] 测速 %d 个候选（并发 %d · 1 请求/模型）\n"
          % (len(uniq), jobs))
    scored = []
    with ThreadPoolExecutor(max_workers=jobs) as ex:
        futs = {ex.submit(bench_one,
                          {"id": c["id"], "url": c["url"], "apiKey": c["key"],
                           "vendor": c["src"]}, args.bench_timeout, False): c
                for c in uniq}
        for f in as_completed(futs):
            try:
                r = f.result()
            except Exception as e:
                c = futs[f]
                r = {"model": c["id"], "ok": False, "status": "ERROR",
                     "ttft": None, "err": str(e)[:40]}
            scored.append(r)
            print("  %-44s %s" % (str(r["model"])[:44],
                                  ("%.2fs" % r["ttft"]) if r["ok"]
                                  else str(r["status"])))
            sys.stdout.flush()

    ok = sorted([r for r in scored if r["ok"]], key=lambda r: r["ttft"])
    if not ok:
        print("\n没有任何候选通过测速（可能全被限流）。稍后重试。")
        return 2

    # 留余量：决赛选手取 4 倍，工具验证失败的可以让后面递补
    shortlist = ok[:max(top * 4, 12)]
    print("\n[2/3] 对最快的 %d 个验工具调用（并发 %d · 1 请求/模型）\n"
          % (len(shortlist), jobs))
    with ThreadPoolExecutor(max_workers=jobs) as ex:
        futs = {ex.submit(tool_probe, {"id": r["model"],
                                       "url": by_id[r["model"]]["url"],
                                       "apiKey": by_id[r["model"]]["key"]},
                          args.bench_timeout): r
                for r in shortlist}
        for f in as_completed(futs):
            r = futs[f]
            try:
                hit, ms, det = f.result()
            except Exception as e:
                hit, ms, det = False, 0, str(e)[:40]
            r["tool_ok"], r["tool_ms"], r["tool_det"] = hit, ms, det
            print("  %-44s %s" % (str(r["model"])[:44],
                                  ("工具 OK %dms" % ms) if hit
                                  else "工具失败：%s" % det[:40]))
            sys.stdout.flush()

    # 综合耗时 = 首字延迟 + 工具调用耗时。不能只看首字：实测
    # nemotron-3.5-super-vl-free 首字 1.26s 全场最快，但工具调用要 30.8s，
    # 在 WorkBuddy 里每轮都要等半分钟，纯按首字排会把它捧成第一名。
    for r in ok:
        r["score"] = (r["ttft"] or 0) + ((r.get("tool_ms") or 0) / 1000.0)
    finals = sorted([r for r in ok if r.get("tool_ok")], key=lambda r: r["score"])
    picked = finals[:top]

    print("\n[3/3] 入选 %d 个（按「首字 + 工具调用」综合排序）\n" % len(picked))
    print("%-4s %-42s %8s %10s %8s %s"
          % ("#", "MODEL ID", "首字", "工具调用", "综合", "来源"))
    print("-" * 90)
    for i, r in enumerate(picked, 1):
        print("%-4d %-42s %7.2fs %9dms %7.2fs %s"
              % (i, str(r["model"])[:42], r["ttft"], r["tool_ms"],
                 r["score"], by_id[r["model"]]["src"]))

    dropped = [r for r in ok if not r.get("tool_ok")]
    if dropped:
        print("\n因调不动工具被剔除 %d 个：%s"
              % (len(dropped), "、".join(str(r["model"]) for r in dropped[:6])))
    slower = finals[top:]
    if slower:
        print("能调工具但综合更慢（未入选）：%s"
              % "、".join("%s(%.1fs)" % (str(r["model"])[:30], r["score"])
                         for r in slower[:5]))
    if len(finals) < top:
        print("注意：只有 %d 个通过工具验证，凑不满 %d 个。" % (len(finals), top))

    # 决定哪些旧条目要留。这里有个坑必须先处理：来源没扫成功时，它的模型
    # 根本进不了候选池、测不到，如果照常按「没入选」删掉，等于因为「没参加
    # 考试」判它不及格。实测踩过两次：桥接没起时误删 space-bunny，Kilo 目录
    # 超时时误删 beam-free。所以按来源判定：那个源没扫成功就整批原样保留。
    picked_ids = {r["model"] for r in picked}
    kept_stale = []

    def _src_of(m):
        u = str(m.get("url") or "")
        if "kilo.ai" in u:
            return "Kilo"
        if "127.0.0.1" in u or "localhost" in u:
            return "Zen"
        return ""

    def _keep(m):
        if not is_auto_manageable(m):
            return True                       # 自有 key / 付费 / 自建模型，永不自动删
        if m.get("id") in picked_ids:
            return False                      # 入选的会重新生成
        s_ = _src_of(m)
        if s_ and not sources_ok.get(s_):
            kept_stale.append("%s（%s 本轮未扫到）" % (m.get("id"), s_))
            return True                       # 没参赛，不算输
        return False

    keep = [m for m in existing if _keep(m)]
    new_models = []
    for r in picked:
        c = by_id[r["model"]]
        if c["src"] == "Kilo":
            new_models.append(kilo_model(
                c["id"], "%s (Free)" % c["id"].split("/")[-1],
                supports_images=bool(c.get("images")),
                supports_reasoning=bool(c.get("reasoning")),
                supports_tool=bool(c.get("tools"))))
        else:
            new_models.append(zen_model(c["id"], bridge_base=base))

    if args.dry_run:
        print("\n--dry-run：未写入。正式执行会把免费模型替换为上面 %d 个。"
              % len(new_models))
        return 0

    bk = backup(path)
    save_models(path, keep + new_models)
    if bk:
        print("\n已备份：%s" % bk)
    keep_ids = {m.get("id") for m in keep}
    removed = [m.get("id") for m in existing
               if is_auto_manageable(m) and m.get("id") not in keep_ids
               and m.get("id") not in picked_ids]
    print("%s 已更新：免费模型 %d 个，另有你原有的 %d 个照旧保留。"
          % (path, len(new_models), len(keep_ids)))
    if removed:
        print("移出 %d 个（更慢或调不动工具）：%s"
              % (len(removed), ", ".join(str(x) for x in removed[:8])))
    if kept_stale:
        print("\n注意：%d 个模型本轮没参赛（来源没扫到），已原样保留：" % len(kept_stale))
        for x in kept_stale[:6]:
            print("      %s" % x)
        print("      它们不一定差，只是没测。想公平比较就修好对应来源再 --pick 一次。")
    print("验证：--verify    再测：--bench")
    return 0


def _print_bench_table(results, show_tool=False, top=0):
    ok = [r for r in results if r["ok"]]
    bad = [r for r in results if not r["ok"]]
    ok.sort(key=lambda r: r["ttft"])

    head = "%-4s %-40s %8s %8s %8s" % ("#", "MODEL ID", "首字", "总耗时", "字/秒")
    if show_tool:
        head += " %9s" % "工具调用"
    print(head)
    print("-" * (74 + (10 if show_tool else 0)))
    for i, r in enumerate(ok, 1):
        line = "%-4d %-40s %7.2fs %7.2fs %7.1f" % (
            i, str(r["model"])[:40], r["ttft"], r["total"], r["cps"])
        if show_tool:
            t = r.get("tool")
            line += " %9s" % ("%dms%s" % (t["ms"], "" if t["ok"] else "未调")
                              if t else "-")
        print(line)
        if top and i == top and len(ok) > top:
            print("  ---- 以上为前 %d 名，下面是陪跑的（不用装） ----" % top)

    if bad:
        print("\n未通过 %d 个：" % len(bad))
        for r in bad:
            print("  %-40s %-10s %s" % (str(r["model"])[:40], r["status"],
                                        r["err"][:56]))
    if ok:
        best = ok[0]
        print("\n最快：%s（首字 %.2fs · %.0f 字/秒）"
              % (best["model"], best["ttft"], best["cps"]))
        quick = [r for r in ok if r["ttft"] and r["ttft"] <= 2.0]
        if quick:
            print("跟手（首字 ≤2s）%d 个：%s"
                  % (len(quick), "、".join(str(r["model"]) for r in quick[:6])))
        slow = [r for r in ok if r["ttft"] and r["ttft"] > 6.0]
        if slow:
            print("偏慢（首字 >6s，日常会明显等）：%s"
                  % "、".join(str(r["model"]) for r in slow))


def cmd_bench(args):
    path = args.models
    models = load_models(path)
    if args.bench_all:
        pool = [m for m in models if isinstance(m, dict) and m.get("url")]
    else:
        pool = [m for m in models if is_managed(m)]
    if not pool:
        print("没有可测的模型（%s）。先运行：python install_free_llms.py" % path)
        return 1

    jobs = max(1, min(8, args.bench_jobs or 4))
    print("测速：%d 个模型 · 并发 %d · 流式请求（TTFT=首字延迟）"
          % (len(pool), jobs))
    if args.bench_tool:
        print("含工具调用耗时（每个模型多 1 次请求）")
    print()

    results = []
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=jobs) as ex:
        futs = {ex.submit(bench_one, m, args.bench_timeout, args.bench_tool): m
                for m in pool}
        for f in as_completed(futs):
            try:
                r = f.result()
            except Exception as e:            # 兜底，避免一个崩掉拖死整轮
                mm = futs[f]
                r = {"model": mm.get("id"), "ok": False, "status": "ERROR",
                     "ttft": None, "total": None, "chars": 0, "cps": None,
                     "sample": "", "err": str(e)[:80], "tool": None,
                     "vendor": mm.get("vendor") or "", "name": mm.get("id")}
            results.append(r)
            print("  %-42s %s" % (str(r["model"])[:42],
                                  ("首字 %.2fs" % r["ttft"]) if r["ok"]
                                  else "%s · %s" % (r["status"], r["err"][:40])))
            sys.stdout.flush()

    print("\n实际耗时 %.1fs\n" % (time.time() - t0))
    _print_bench_table(results, show_tool=args.bench_tool, top=args.top)

    if args.bench_json:
        try:
            payload = {"ts": time.strftime("%Y-%m-%d %H:%M:%S"),
                       "prompt": BENCH_PROMPT, "results": results}
            with open(args.bench_json, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)
            print("\n结果已写入 %s" % args.bench_json)
        except Exception as e:
            print("\n写 JSON 失败：%s" % str(e)[:80])

    return 0 if any(r["ok"] for r in results) else 2


# ---------------------------------------------------------------------------
# 国外平台可达性探测
# ---------------------------------------------------------------------------

# (平台, 模型列表端点, 是否需 key, 可达性说明)
# 已移除 OpenRouter：公开清单免 key 可读，但实际调用必须有自己的 API Key，
# 本机长期无法注册，留着只是一串用不了的模型名。
FOREIGN_PLATFORMS = [
    ("Groq", "https://api.groq.com/openai/v1/models", True,
     "需 key，国内常被 CF 拦"),
    ("Together", "https://api.together.xyz/v1/models", True,
     "需 key，国内常被 CF 拦"),
    ("HuggingFace", "https://router.huggingface.co/api/v1/models", True,
     "需 HF Token，国内常被代理 502"),
    ("Mistral", "https://api.mistral.ai/v1/models", True,
     "需 key，国内常不可达"),
    ("Google AI", "https://generativelanguage.googleapis.com/v1beta/models", True,
     "需 key，国内常不可达"),
]


def probe_foreign(verbose=False):
    """探测国外平台可达性：只回答「本机网络能不能连上」，不拉模型清单。

    这些平台的目录端点全部要求 Authorization，免 key 拉不到；国内直连又大多
    被代理或 Cloudflare 拦。所以这里的唯一作用是确认「为什么不用它们」，
    而不是提供候选模型——候选一律来自 Kilo 目录、Zen 目录和本地桥接。

    返回 [(平台, 是否可达, 标签, 说明)]。
    """
    print("=" * 74)
    print("国外平台可达性探测（%s）" % time.strftime("%Y-%m-%d %H:%M:%S"))
    print("=" * 74)
    reachable = []
    for name, url, needs_key, note in FOREIGN_PLATFORMS:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            r = urllib.request.urlopen(req, timeout=15)
            code = r.status
            tag = "可达" if code == 200 else "可达但需鉴权(%d)" % code
            reachable.append((name, True, tag, note))
            print("  [%-12s] %s  %s" % (name, tag, note))
        except urllib.error.HTTPError as e:
            reachable.append((name, True, "可达但需鉴权(%d)" % e.code, note))
            print("  [%-12s] 可达但需鉴权(%d)  %s" % (name, e.code, note))
        except Exception as e:
            reachable.append((name, False, "不可达(%s)" % type(e).__name__, note))
            print("  [%-12s] 不可达  %s  | %s" % (name, note, str(e)[:60]))

    ok = [r[0] for r in reachable if r[1]]
    print("\n即：%s" % ("、".join(ok) + " 网络可达，但仍需各自 Key。" if ok
                      else "全部不可达——只能走 Kilo / Zen 桥接 / 智谱。"))
    return reachable


# ---------------------------------------------------------------------------
# OpenCode Zen 免费通道探测
# ---------------------------------------------------------------------------

def _detect_opencode_client():
    """返回 (已安装: bool, 路径: str)。"""
    win = os.path.join(os.path.expanduser("~"), ".opencode", "bin",
                       "opencode.exe")
    if os.path.isfile(win):
        return True, win
    p = shutil.which("opencode")
    if p:
        return True, p
    for cand in (
        os.path.join(os.path.expanduser("~"), ".opencode", "bin", "opencode"),
        "/usr/local/bin/opencode",
    ):
        if os.path.isfile(cand):
            return True, cand
    return False, ""


# OpenCode Zen 免费模型识别的辅助：拉目录 + 逐个分类
ZEN_FREE_STATE = os.path.join(os.path.expanduser("~"), ".workbuddy",
                              "opencode_zen_state.json")


def detect_bridge(timeout=2.5):
    """探测本地 zen_bridge 是否存活。返回 (base_url, info) ；没活返回 ("", {})。

    为什么以桥接为准：Zen 免费层封了直连，直连 403 是**预期行为**，
    不代表模型不可用；只有桥接活着，「这些免费模型本机真能调」才成立。
    桥接没跑时把它们装进 models.json 只会得到一堆连不上的条目。
    """
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for base in BRIDGE_HOSTS:
        try:
            req = urllib.request.Request(base + "/health",
                                         headers={"User-Agent": UA})
            info = json.loads(opener.open(req, timeout=timeout)
                              .read().decode("utf-8", "replace"))
            # 只认桥接自己的 /health（带 bridge_model 字段），避免撞上别的服务
            if isinstance(info, dict) and info.get("bridge_model") is not None:
                return base, info
        except Exception:
            continue
    return "", {}


ZEN_BRIDGE_SCRIPT = os.path.join(
    os.path.expanduser("~"), ".workbuddy", "skills",
    "claude-code-third-party-model", "scripts", "zen_bridge.py")
OPENCODE_SERVE_PORT = 41234


class ZenBridgeSession(object):
    """--sync 期间按需拉起 opencode serve + zen_bridge，结束后默认保留常驻。

    常驻原因：写进 models.json 的 Zen 模型指向 127.0.0.1:8787，WorkBuddy 自身
    不会启动桥接；若同步完就停掉，这些模型会变成「装了却连不上」的死条目。
    仅当 --stop-bridge-after 时才逆序停掉并清理临时日志。
    进入时若桥接已存活则直接复用，且不负责停止（不打断用户自己的会话）。
    拉起失败不会抛异常，只降级为「仅 Kilo」，保证定时任务不会整体崩掉。
    """
    def __init__(self, log_dir=None, keep=False):
        self.base = ""
        self.info = {}
        self.keep = keep
        self.pids = []
        self.log_dir = log_dir or os.path.join(os.path.expanduser("~"), ".workbuddy")
        self.logs = []

    def __enter__(self):
        self.base, self.info = detect_bridge()
        if self.base:
            print("[sync-zen] 桥接已存活，直接复用：%s" % self.base)
            return self
        ok_bin, opencode = _detect_opencode_client()
        if not ok_bin or not os.path.isfile(ZEN_BRIDGE_SCRIPT):
            print("[sync-zen] 未找到 opencode 或 zen_bridge.py，本轮跳过 Zen")
            return self

        flags = (0x00000008 | 0x08000000) if os.name == "nt" else 0
        serve_log = os.path.join(self.log_dir, ".opencode_serve_sync.log")
        bridge_log = os.path.join(self.log_dir, ".zen_bridge_sync.log")
        self.logs = [serve_log, bridge_log]
        cmds = [
            [opencode, "serve", "--port", str(OPENCODE_SERVE_PORT),
             "--hostname", "127.0.0.1"],
            [sys.executable, ZEN_BRIDGE_SCRIPT, "--port", "8787",
             "--sdk-port", str(OPENCODE_SERVE_PORT),
             "--opencode-bin", opencode],
        ]
        for cmd, logfile in zip(cmds, self.logs):
            try:
                with open(logfile, "w", encoding="utf-8") as f:
                    p = subprocess.Popen(cmd, creationflags=flags,
                                         stdout=f, stderr=subprocess.STDOUT)
                self.pids.append(p.pid)
            except Exception as e:
                print("[sync-zen] 启动失败（%s），降级为仅 Kilo" % str(e)[:80])
                self.stop()
                return self
        print("[sync-zen] 已临时拉起 serve(%d) + bridge(%d)，等待就绪…"
              % (self.pids[0], self.pids[1]))
        for _ in range(40):
            base, info = detect_bridge(timeout=1.0)
            if base:
                self.base, self.info = base, info
                print("[sync-zen] 桥接就绪：%s" % base)
                return self
            time.sleep(0.5)
        print("[sync-zen] 桥接 20s 内未就绪，降级为仅 Kilo")
        self.stop()
        return self

    def stop(self):
        for pid in reversed(self.pids):
            try:
                if os.name == "nt":
                    subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"],
                                   stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL, timeout=15)
                else:
                    os.kill(pid, 15)
            except Exception:
                pass
        self.pids = []
        for logfile in self.logs:
            try:
                if os.path.isfile(logfile):
                    os.remove(logfile)
            except OSError:
                pass
        self.logs = []

    def __exit__(self, exc_type, exc, tb):
        if self.keep and self.base:
            print("[sync-zen] 桥接保持常驻（%s），已写入的 Zen 模型可随时调用" % self.base)
            return
        if self.pids:
            self.stop()
            print("[sync-zen] --stop-bridge-after：已逆序停止链路，恢复原状")


def _zen_fetch_free_catalog():
    """拉 Zen 目录（免 key），返回当前免费模型 id 列表。失败抛异常。"""
    req = urllib.request.Request(ZEN_MODELS_URL, headers={"User-Agent": UA})
    data = json.loads(urllib.request.urlopen(req, timeout=20).read())
    ids = [m.get("id") for m in data.get("data", []) if m.get("id")]
    free = sorted(i for i in ids
                  if i.endswith("-free") or i in ZEN_STEALTH_FREE)
    return ids, free


def _zen_classify(mid):
    """直连探测单个 Zen 免费模型，返回 (状态, 说明)。

    状态：OK(直连可用) / GEO(地区封锁·所在地区不可用) / GATED(需客户端内用) /
          RATELIMIT(限流) / DOWN(已下线) / PAID(需付费鉴权) / ERROR / NET

    ⚠️ 两种 403 必须区分（2026-10-16 实测），否则会把「根本用不了」误报成可用：
      · "This model is not available in your country"
        → 地区封锁。**在 opencode 客户端内同样不可用**，对大陆用户等于没有。
      · "free tier can only be used from within OpenCode"
        → 仅限客户端内调用，客户端内可用，直连 403 属预期、非故障。
    """
    st, data = _post(ZEN_URL, "", {
        "model": mid,
        "messages": [{"role": "user", "content": "ping"}],
        "max_tokens": 8,
    }, timeout=20)
    if st == "OK":
        return "OK", "直连 200 可用"
    if st == "RATELIMIT":
        return "RATELIMIT", "429 限流（非故障）"
    if st == "NET":
        return "NET", (data if isinstance(data, str) else str(data))[:70]
    det = data if isinstance(data, str) else str(data)
    low = det.lower()
    # 顺序关键：地区封锁的文案同样含 "403"，必须先判 GEO
    if "your country" in low or "not available in your region" in low:
        return "GEO", "地区封锁：所在地区不可用（客户端内也不可用）"
    if "within opencode" in low or "free tier" in low or "403" in det:
        return "GATED", "仅客户端内可用（直连 403 属预期）"
    if "400" in det and ("unavailable" in low or "not found" in low):
        return "DOWN", "目录外/已下线：%s" % det[:40]
    if "401" in det:
        return "PAID", "需付费鉴权（已转收费）：%s" % det[:40]
    return "ERROR", det[:70]


def _zen_diff(free_now):
    """与上次巡检对比免费模型集合，返回 (新增, 消失) 并更新状态文件。"""
    prev = []
    try:
        with open(ZEN_FREE_STATE, "r", encoding="utf-8") as f:
            prev = json.load(f).get("free_models", [])
    except Exception:
        prev = []
    added = [m for m in free_now if m not in prev]
    removed = [m for m in prev if m not in free_now]
    try:
        with open(ZEN_FREE_STATE, "w", encoding="utf-8") as f:
            json.dump({"free_models": free_now,
                       "updated": time.strftime("%Y-%m-%d %H:%M:%S")},
                      f, ensure_ascii=False, indent=2)
    except Exception:
        pass
    return added, removed


def probe_opencode_zen(verbose=False):
    """OpenCode Zen 免费通道探测（巡检 [3] 段用）。

    Zen 免费层自 2026-10-11 起封 API 直连（403 FreeTierError "free tier can
    only be used from within OpenCode"），所以本函数**不要求直连可用**：
      · 直连 403(FreeTierError) = 模型存在，须在 OpenCode 客户端内使用，非故障
      · 直连 400"Model is unavailable" = 该模型已从免免费目录撤下 → 下线
      · 直连 401 = 已转收费

    输出：当前 Zen 免费模型清单 + 逐个实时状态 + 与上次巡检的变化。
    返回状态字符串：OK / DEGRADED / DOWN / NET / ERROR
    """
    print("=" * 74)
    print("OpenCode Zen 免费通道探测（%s）" % time.strftime("%Y-%m-%d %H:%M:%S"))
    print("=" * 74)

    installed, path = _detect_opencode_client()
    print("  [客户端] %s" % ("已安装：%s" % path if installed
                             else "未检测到 opencode（PATH 与 ~/.opencode 均无）"))
    base, binfo = detect_bridge()
    print("  [桥接] %s" % ("%s 存活（WorkBuddy 经它调用这些模型）" % base
                           if base else
                           "未运行 —— Zen 模型目前对 WorkBuddy 不可用"))

    try:
        total, free = _zen_fetch_free_catalog()
        print("  [目录] %s 可达，共 %d 个模型，其中免费 %d 个"
              % (ZEN_MODELS_URL, len(total), len(free)))
    except Exception as e:
        print("  [目录] 拉取失败：%s" % str(e)[:80])
        print("  结论：Zen 目录不可达（%s）" % type(e).__name__)
        return "NET"

    if not free:
        print("  结论：目录可达，但当前没有任何免费模型（免费档可能已整体下线）。")
        _zen_diff([])
        return "DOWN"

    print("\n  %-34s %-10s %s" % ("免费模型", "状态", "说明"))
    print("  " + "-" * 74)
    counts = {}
    by_status = {}
    for mid in free:
        st, note = _zen_classify(mid)
        counts[st] = counts.get(st, 0) + 1
        by_status.setdefault(st, []).append(mid)
        label = {
            "OK": "直连可用", "GEO": "地区封锁", "GATED": "需客户端",
            "RATELIMIT": "限流", "DOWN": "已下线", "PAID": "转收费",
            "ERROR": "异常", "NET": "不可达",
        }.get(st, st)
        print("  %-34s %-10s %s" % (mid[:34], label, note[:52]))
        sys.stdout.flush()
        time.sleep(0.4)

    # 地区封锁(GEO)不计入可用：对所在地区用户等于不存在
    usable = counts.get("OK", 0) + counts.get("GATED", 0) + counts.get("RATELIMIT", 0)
    print("\n  当前地区可用 %d / %d（直连 %d · 需客户端 %d · 限流 %d）"
          % (usable, len(free), counts.get("OK", 0), counts.get("GATED", 0),
             counts.get("RATELIMIT", 0)))
    if counts.get("GEO"):
        print("  地区封锁 %d 个（客户端内也不可用）：%s"
              % (counts["GEO"], ", ".join(by_status["GEO"])))
    if counts.get("DOWN"):
        print("  已下线 %d 个（上游撤出免费档）：%s"
              % (counts["DOWN"], ", ".join(by_status["DOWN"])))
    if counts.get("PAID"):
        print("  已转收费 %d 个（别误用）：%s"
              % (counts["PAID"], ", ".join(by_status["PAID"])))

    added, removed = _zen_diff(free)
    if added:
        print("  较上次新增：%s" % ", ".join(added))
    if removed:
        print("  较上次消失：%s" % ", ".join(removed))
    if not added and not removed:
        print("  较上次：无变化")

    if usable == 0:
        print("  结论：当前所在地区取不到任何可用的 Zen 免费模型。")
        return "GEO_BLOCKED" if counts.get("GEO") else "DOWN"
    if installed:
        print("  结论：%d 个免费模型可在 opencode 客户端内使用；"
              "直连 403 属预期、非故障。" % usable)
        if by_status.get("GATED"):
            print("  手动试用：opencode run -m opencode/%s \"ping\""
                  % by_status["GATED"][0])
    else:
        print("  注意：本机未检测到 opencode 客户端，即使模型可用也无法实际使用。")

    if counts.get("DOWN") or counts.get("PAID"):
        return "DEGRADED"
    if counts.get("ERROR") or counts.get("NET"):
        return "ERROR"
    return "OK"


# ---------------------------------------------------------------------------
# watch 模式
# ---------------------------------------------------------------------------

WATCH_STATES = {
    "OK": ("可用", True),
    "NO_TOOL": ("可用但不支持工具调用", True),
    "RATELIMIT": ("限流（不算故障）", True),
    "DOWN": ("已下线/不可用", False),
    "ERROR": ("异常", False),
}


def _state_path(args):
    base = os.path.dirname(os.path.abspath(args.models))
    return os.path.join(base, "free_llm_watch_state.json")


def _load_state(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _save_state(path, state):
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def _append_log(path, line):
    try:
        d = os.path.dirname(path)
        if d and not os.path.isdir(d):
            os.makedirs(d)
        with open(path, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def do_watch(args):
    """定期探测已装模型的状态，变化时报告。"""
    models = load_models(args.models)
    managed = [m for m in models
               if is_managed(m)]
    if not managed:
        print("配置里没有本脚本管理的模型。先运行：python install_free_llms.py")
        return 1

    statefile = _state_path(args)
    logfile = args.watch_log or os.path.join(
        os.path.dirname(os.path.abspath(args.models)), "free_llm_watch.log")

    interval = max(60, args.watch_interval)
    max_rounds = args.watch_rounds if args.watch_rounds > 0 else 0

    print("=" * 74)
    print("watch 模式：每 %d 秒探测一次，单请求/模型（省额度）" % interval)
    print("模型数：%d" % len(managed))
    print("状态文件：%s" % statefile)
    print("日志：%s" % logfile)
    print("变化会即时打印；按 Ctrl+C 退出")
    if max_rounds:
        print("本轮将跑 %d 轮后自动退出" % max_rounds)
    print("=" * 74)

    prev = _load_state(statefile)
    round_no = 0
    try:
        while max_rounds == 0 or round_no < max_rounds:
            round_no += 1
            print("\n[%s] 第 %d 轮探测"
                  % (time.strftime("%Y-%m-%d %H:%M:%S"), round_no))
            cur = {}
            alive = 0
            changes = 0
            for m in managed:
                st, det = probe_once(m)
                label, ok = WATCH_STATES.get(st, (st, False))
                cur[m.get("id")] = {"status": st, "detail": det,
                                    "ts": time.strftime("%Y-%m-%d %H:%M:%S")}
                if st == "OK":
                    alive += 1
                old = (prev.get(m.get("id")) or {}).get("status")
                if old and old != st:
                    changes += 1
                    print("  %-46s %-22s  <<< 变了: %s -> %s"
                          % (str(m.get("id"))[:46], label, old, st))
                    _append_log(logfile, "[%s] %s: %s -> %s (%s)"
                                % (time.strftime("%Y-%m-%d %H:%M:%S"),
                                   m.get("id"), old, st, det))
                else:
                    print("  %-46s %-22s" % (str(m.get("id"))[:46], label))
                sys.stdout.flush()
                time.sleep(args.watch_gap)
            _save_state(statefile, cur)
            print("  -> 可用 %d / %d%s"
                  % (alive, len(managed),
                     ("（%d 个变化）" % changes) if changes else "（无变化）"))
            prev = cur
            if max_rounds == 0 or round_no < max_rounds:
                time.sleep(interval)
    except KeyboardInterrupt:
        print("\n已停止。状态文件保留在 %s" % statefile)
        return 0
    return 0


def fetch_kilo_free_models():
    """从 Kilo 网关拉当前真实的免费模型清单，返回 (模型列表, 错误)。

    这里的**关键改进**是利用网关元数据代替盲猜，三处口径都更准：

      isFree        比 pricing.prompt==0 更可靠。反例：google/lyria-* 的
                    prompt/completion 定价都是 "0"，但实际按首收费，isFree=false。
                    只看价格会把音乐生成模型当免费聊天模型装进来。
      output_modalities  只留 ["text"]。lyria 是 text->text+audio，装进来
                    用文字请求它只会得到空回复。
      supported_parameters 含 "tools" 才声明支持工具调用，省掉一轮试错；
                    input_modalities 含 "image" 才是真读图。

    每个条目：{"id","name","ctx","images","tools","reasoning"}
    """
    url = KILO_URL.rsplit("/chat/completions", 1)[0] + "/models"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    data = None
    err = ""
    # 目录端点偶尔会读超时（尤其刚跑完一轮并发测速、网络还没缓过来）。
    # 这里失败会直接导致「已装的 Kilo 模型被误判成已下线」，所以必须重试。
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            data = json.loads(opener.open(req, timeout=40)
                              .read().decode("utf-8", "replace"))
            break
        except Exception as e:
            err = "%s: %s" % (type(e).__name__, str(e)[:70])
            if attempt < 2:
                time.sleep(3)
    if data is None:
        return None, "拉取失败（已重试 3 次）：%s" % err

    out = []
    for m in (data.get("data") or []):
        mid = m.get("id")
        if not mid:
            continue
        # 排除聚合路由别名：openrouter/free 这类条目首选模型不确定，
        # 这一轮快下一轮慢，和「挑性能最好的」直接冲突。
        if "openrouter" in mid.lower():
            continue
        arch = m.get("architecture") or {}
        outs = arch.get("output_modalities")
        if outs and list(outs) != ["text"]:
            continue                     # 音频/图片输出模型，不是聊天模型
        free = m.get("isFree")
        if free is None:                 # 字段缺失时退回价格判断
            pr = m.get("pricing") or {}
            try:
                free = (float(pr.get("prompt", 1) or 0) == 0
                        and float(pr.get("completion", 1) or 0) == 0)
            except (TypeError, ValueError):
                free = False
        if not free:
            continue
        sp = m.get("supported_parameters") or []
        out.append({
            "id": mid,
            "name": m.get("name") or mid,
            "ctx": m.get("context_length") or 0,
            "images": "image" in (arch.get("input_modalities") or []),
            "tools": "tools" in sp,
            "reasoning": ("reasoning" in sp or "include_reasoning" in sp),
        })
    return out, None


# ---------------------------------------------------------------------------
# 各子命令
# ---------------------------------------------------------------------------

def cmd_list(args):
    path = args.models
    models = load_models(path)
    if not models:
        print("配置文件为空或不存在：%s" % path)
        return 0
    print("配置文件：%s（共 %d 个模型）\n" % (path, len(models)))
    print("%-46s %-14s %s" % ("MODEL ID", "VENDOR", "本脚本管理"))
    print("-" * 78)
    for m in models:
        owned = is_managed(m)
        print("%-46s %-14s %s" % (
            str(m.get("id"))[:46], str(m.get("vendor"))[:14],
            "是" if owned else "-"))
    return 0


def build_targets(args):
    global ZHIPU_KEY, DISCOVERY_KEY
    targets = list(FREE_MODELS)
    # key 一律命令行优先；否则从 models.json 里已有条目读回（可能是 WorkBuddy
    # 加密 dict，原样带回不落明文），这样 --auto / --pick 自愈时不会洗掉已装模型。
    existing_key_by_vendor = {}
    try:
        path = find_models_path()
        if path:
            with open(path, encoding="utf-8") as f:
                for m in json.load(f):
                    if isinstance(m, dict) and m.get("apiKey"):
                        existing_key_by_vendor.setdefault(m.get("vendor"), m["apiKey"])
    except Exception:
        pass
    if args.zhipu_key:
        ZHIPU_KEY = args.zhipu_key
    elif not ZHIPU_KEY:
        ZHIPU_KEY = existing_key_by_vendor.get("Zhipu AI", "")
    if args.discovery_key:
        DISCOVERY_KEY = args.discovery_key
    elif not DISCOVERY_KEY:
        DISCOVERY_KEY = existing_key_by_vendor.get("InternLM", "")
    if ZHIPU_KEY:
        # FREE_MODELS 里已含 glm-4-flash / glm-4v-flash，
        # 这里只补一个纯推理档（不支持结构化工具调用，仅聊天/推理用）。
        targets.append(
            zhipu_model("glm-z1-flash", "GLM-Z1-Flash (Free·纯推理·无工具)",
                        supports_reasoning=True, supports_tool=False)
        )
    if DISCOVERY_KEY:
        # 书生 Discovery 免费 512K 梯队（2026-12-22 实测 3 档全通）
        targets.extend([
            discovery_model("Atria-Dawn",
                            "Atria-Dawn (书生Discovery·免费·512K·Agent最强)"),
            discovery_model("Sage-A1.5-1124",
                            "Sage-A1.5-1124 (书生Discovery·免费·512K·多模态·A1.5新版)",
                            supports_images=True),
            discovery_model("Sage-S2.1-Flash",
                            "Sage-S2.1-Flash (书生Discovery·免费·512K·多模态Flash)",
                            supports_images=True),
        ])
    if args.deepseek_key:
        targets.append({
            "id": "deepseek-v4-flash",
            "name": "DeepSeek-V4 Flash (付费)",
            "vendor": "DeepSeek",
            "url": "https://api.deepseek.com/chat/completions",
            "apiKey": args.deepseek_key,
            "supportsToolCall": True,
            "supportsImages": True,
            "supportsReasoning": True,
            "reasoning": dict(REASONING),
        })
    return targets


def do_install(args, targets):
    path = args.models
    existing = load_models(path)

    by_id = {m.get("id"): m for m in existing if isinstance(m, dict)}
    added, updated, skipped = [], [], []

    for t in targets:
        cur = by_id.get(t["id"])
        if cur is None:
            existing.append(t)
            added.append(t["id"])
        elif args.force:
            idx = existing.index(cur)
            existing[idx] = t
            updated.append(t["id"])
        elif cur.get("url") == t["url"] and cur.get("apiKey") == t["apiKey"]:
            skipped.append(t["id"])
        else:
            skipped.append("%s（URL/Key 不同，保留你现有的）" % t["id"])

    print("配置文件：%s" % path)
    print("新增 %d 个 · 覆盖 %d 个 · 跳过 %d 个\n"
          % (len(added), len(updated), len(skipped)))
    for i in added:
        print("  [新增] %s" % i)
    for i in updated:
        print("  [覆盖] %s" % i)
    for i in skipped:
        print("  [跳过] %s" % i)

    if args.dry_run:
        print("\n--dry-run：未写入任何文件。去掉该参数即可实际安装。")
        return 0

    bk = backup(path)
    if bk:
        print("\n已备份：%s" % bk)

    save_models(path, existing)
    print("已写入 %s（共 %d 个模型）\n" % (path, len(existing)))
    return 0


def do_verify(args):
    path = args.models
    models = load_models(path)
    managed = [m for m in models
               if is_managed(m)]
    if args.deepseek_key or args.zhipu_key:
        managed = models
    if not managed:
        print("配置里没有本脚本管理的模型。先运行：python install_free_llms.py")
        return 1

    jobs = max(1, min(8, getattr(args, "jobs", 3) or 3))
    print("验证 %d 个模型（真实请求 + function calling，并发 %d）\n"
          % (len(managed), jobs))
    print("%-46s %-7s %s" % ("MODEL ID", "结果", "详情"))
    print("-" * 100)

    # 并发跑：结果按完成先后打印（每行自带模型名，顺序乱不影响可读性），
    # 汇总时再按原清单顺序整理。
    res = {}
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=jobs) as ex:
        futs = {ex.submit(verify_model, m): m for m in managed}
        for f in as_completed(futs):
            m = futs[f]
            try:
                ok, det = f.result()
            except Exception as e:
                ok, det = False, "%s: %s" % (type(e).__name__, str(e)[:60])
            res[m.get("id")] = (ok, det)
            print("%-46s %-7s %s" % (str(m.get("id"))[:46],
                                    "OK" if ok else "FAIL", det[:50]))
            sys.stdout.flush()

    ordered = [res.get(m.get("id"), (False, "未执行")) for m in managed]
    passed = [m.get("id") for m, (ok, _) in zip(managed, ordered) if ok]
    failed = [m.get("id") for m, (ok, _) in zip(managed, ordered) if not ok]

    print("\n通过 %d / %d（耗时 %.1fs，并发 %d）"
          % (len(passed), len(managed), time.time() - t0, jobs))
    if failed:
        print("失败：%s" % ", ".join(failed))
        print("\n排查顺序：① 等几分钟再试（免费池高峰会限流）"
              " ② 看日志确认请求 URL 正确  ③ 该模型可能已下线"
              "  ④ Zen 模型要先跑本地桥接（--discover 会显示桥接状态）")
    return 0 if not failed else 2


def do_report(args):
    """一轮完整体检 = 可用性验证 + 速度评测 + 新模型扫描 + 渠道状态。

    顺序是刻意的：先确认「能用」再谈「快」，不可用的模型不占测速名额；
    最后扫新货，回答「有没有更值得换的」。适合挂定时任务。
    """
    path = args.models
    models = load_models(path)
    managed = [m for m in models
               if is_managed(m)]
    jobs = max(1, min(8, getattr(args, "jobs", 3) or 3))

    print("=" * 74)
    print("免费模型体检（%s）" % time.strftime("%Y-%m-%d %H:%M:%S"))
    print("=" * 74)
    print("\n[1] 已装免费模型可用性（真实请求 + 工具调用，并发 %d）\n" % jobs)
    passed, failed = [], []
    alive = []
    if not managed:
        print("  配置里没有本脚本管理的模型（Kilo/Zen/智谱）。先运行：")
        print("  python install_free_llms.py  [--zhipu-key KEY]")
    else:
        print("%-46s %-7s %s" % ("MODEL ID", "结果", "详情"))
        print("-" * 100)
        res = {}
        with ThreadPoolExecutor(max_workers=jobs) as ex:
            futs = {ex.submit(verify_model, m): m for m in managed}
            for f in as_completed(futs):
                m = futs[f]
                try:
                    ok, det = f.result()
                except Exception as e:
                    ok, det = False, "%s: %s" % (type(e).__name__, str(e)[:50])
                res[m.get("id")] = (ok, det)
                print("%-46s %-7s %s" % (str(m.get("id"))[:46],
                                        "OK" if ok else "FAIL", det[:46]))
                sys.stdout.flush()
        for m in managed:
            ok, _ = res.get(m.get("id"), (False, ""))
            (passed if ok else failed).append(m.get("id"))
            if ok:
                alive.append(m)
        print("\n通过 %d / %d" % (len(passed), len(managed)))

    print("\n[2] 速度排名（只测上一步通过的）")
    if alive:
        print()
        results = []
        with ThreadPoolExecutor(max_workers=jobs) as ex:
            futs = [ex.submit(bench_one, m, args.bench_timeout, False)
                    for m in alive]
            for f in as_completed(futs):
                try:
                    results.append(f.result())
                except Exception:
                    pass
        _print_bench_table(results, top=args.top)
    else:
        print("  没有可用模型，跳过测速。")

    print("\n[3] 新免费模型扫描（三源）")
    cands, notes, _, sources_ok = _scan_sources()
    for name, txt in notes:
        print("  [%-4s] %s" % (name, txt))
    installed = {m.get("id") for m in models if isinstance(m, dict)}
    seen, fresh = set(), []
    for c in cands:
        if c["id"] in seen:
            continue
        seen.add(c["id"])
        if c["id"] not in installed:
            fresh.append(c["id"])
    cap = args.top or 5
    print("  候选 %d 个，其中未装 %d 个" % (len(seen), len(fresh)))
    for mid in fresh[:cap]:
        print("    + %s" % mid)
    if len(fresh) > cap:
        print("    …还有 %d 个（不列了，--pick 会直接测速选最优）"
              % (len(fresh) - cap))

    print("\n[4] OpenCode Zen 通道")
    oc_status = probe_opencode_zen()

    print("\n[汇总]")
    print("  本机可用：%d / %d" % (len(passed), len(managed)))
    if failed:
        print("  异常：%s" % ", ".join(failed))
        print("  → 多为高峰限流，稍后重跑 --verify 再判断；确属下线再清理。")
    if fresh:
        print("  可装的新模型：%d 个 → --discover --install-new" % len(fresh))
    oc_label = {
        "OK": "可用（免费模型均在架，需经 OpenCode 客户端/桥接调用）",
        "DEGRADED": "部分变化（有模型下线/转收费，见 [4] 段）",
        "GEO_BLOCKED": "当前地区取不到任何可用免费模型（见 [4] 段封锁名单）",
        "DOWN": "免费档已整体下线",
        "ERROR": "异常",
        "NET": "不可达（目录拉取失败）",
    }.get(oc_status, oc_status)
    print("  OpenCode Zen：%s" % oc_label)

    rc = 0 if not failed else 2
    if oc_status in ("DOWN", "ERROR", "GEO_BLOCKED", "DEGRADED"):
        rc = max(rc, 2)
    return rc


def _scan_sources():
    """扫三源，返回 (候选列表, 每个源的摘要行, 桥接信息, 各源是否扫成功)。

    候选格式：
      {"src","id","name","ctx","url","key","images","tools","reasoning"}
    能力位来自网关元数据（Kilo）或桥接模拟（Zen），安装时直接落进 models.json，
    不再手写 supportsImages / supportsToolCall。

    第四个返回值 sources_ok 很关键：--pick 只会淘汰「来源扫成功」的模型。
    某个源拉失败时它的模型根本没参赛，按「没入选」删掉等于误杀。
    """
    cands = []
    notes = []
    sources_ok = {"Kilo": False, "Zen": False}

    # 1) Kilo 目录（免 key，直连可用）
    kilo, err = fetch_kilo_free_models()
    if err:
        notes.append(("Kilo", "× %s" % err))
    else:
        sources_ok["Kilo"] = True
        notes.append(("Kilo", "%d 个免费聊天模型（直连可用）" % len(kilo)))
        for m in kilo:
            cands.append({"src": "Kilo", "id": m["id"], "name": m.get("name"),
                          "ctx": m.get("ctx") or 0, "url": KILO_URL,
                          "key": "anonymous", "images": m.get("images", False),
                          "tools": m.get("tools", True),
                          "reasoning": m.get("reasoning", False)})

    # 2) Zen 目录（只有免费档的 id，直连必 403，须经桥接）
    zen_free = []
    try:
        total, zen_free = _zen_fetch_free_catalog()
        notes.append(("Zen", "%d 个模型，免费 %d 个（须经桥接）"
                      % (len(total), len(zen_free))))
    except Exception as e:
        notes.append(("Zen", "× 目录拉取失败：%s" % str(e)[:70]))

    # 3) 本地桥接——决定 Zen 那批到底是「能用」还是「摆设」
    base, info = detect_bridge()
    if base:
        sources_ok["Zen"] = bool(zen_free)
        notes.append(("桥接", "%s 存活（默认 %s · 上游 %s）"
                      % (base, info.get("bridge_model"), info.get("upstream"))))
        for mid in zen_free:
            cands.append({"src": "Zen", "id": mid, "name": None, "ctx": 0,
                          "url": base.rstrip("/") + "/v1/chat/completions",
                          "key": "sk-local",
                          # 桥接自己模拟 function calling，所以工具位恒真
                          "images": False, "tools": True, "reasoning": False})
    else:
        notes.append(("桥接", "未运行 —— Zen 免费模型本机无法调用，暂不列为候选"))
    return cands, notes, (base, info), sources_ok


def cmd_discover(args):
    """多源扫描免费模型，与已装清单做差集。--install-new 直接装上。"""
    path = args.models
    existing = load_models(path)
    installed = {m.get("id") for m in existing if isinstance(m, dict)}

    print("=" * 74)
    print("免费模型多源扫描（%s）" % time.strftime("%Y-%m-%d %H:%M:%S"))
    print("=" * 74)
    print("配置：%s（已装 %d 个）\n" % (path, len(existing)))

    cands, notes, (base, info), sources_ok = _scan_sources()
    for name, txt in notes:
        print("  [%-4s] %s" % (name, txt))
    if not cands:
        print("\n没有扫到任何候选。检查网络后重试。")
        return 1

    # 去重（同 id 只留第一条；Kilo 优先，因为直连不依赖桥接）
    seen, uniq = set(), []
    for c in cands:
        if c["id"] in seen:
            continue
        seen.add(c["id"])
        uniq.append(c)

    print("\n%-44s %-5s %-7s %-8s %s"
          % ("MODEL ID", "来源", "状态", "上下文", "能力"))
    print("-" * 90)
    fresh = []
    for c in uniq:
        new = c["id"] not in installed
        if new:
            fresh.append(c)
        ctx = ("%dk" % (c["ctx"] // 1000)) if c["ctx"] else "-"
        caps = "".join([("工具" if c.get("tools") else ""),
                        ("读图" if c.get("images") else "")]) or "仅对话"
        print("%-44s %-5s %-7s %-8s %s" % (c["id"][:44], c["src"],
                                           "新发现" if new else "已装", ctx, caps))

    print("\n共 %d 个候选：已装 %d · 新发现 %d"
          % (len(uniq), len(uniq) - len(fresh), len(fresh)))

    if not fresh:
        print("没有新模型需要处理。")
        return 0

    # 可以顺手测速：只测新的，才有「值不值得换」的判断依据
    if args.bench_new:
        print("\n--- 对新发现的 %d 个测速（并发 %d）---"
              % (len(fresh), args.bench_jobs or 4))
        pool = [{"id": c["id"], "url": c["url"], "apiKey": c["key"],
                 "vendor": c["src"]} for c in fresh]
        results = []
        with ThreadPoolExecutor(max_workers=max(1, min(8, args.bench_jobs or 4))) as ex:
            futs = {ex.submit(bench_one, m, args.bench_timeout, False): m
                    for m in pool}
            for f in as_completed(futs):
                try:
                    results.append(f.result())
                except Exception:
                    pass
        print()
        _print_bench_table(results, top=args.top)

    if not args.install_new:
        print("\n加 --install-new 装上这些新模型（会先备份 models.json）。")
        if any(c["src"] == "Zen" for c in fresh) and not base:
            print("注意：Zen 模型需要本地桥接运行，当前桥接未启动。")
        return 0

    if args.dry_run:
        print("\n--dry-run：未写入。将新增 %d 个：" % len(fresh))
        for c in fresh:
            print("  [将新增] %-38s %s" % (c["id"][:38], c["src"]))
        return 0

    models = load_models(path)
    added = []
    for c in fresh:
        if c["src"] == "Kilo":
            # 能力位用网关元数据填，不再一律写 supportsImages=False 靠人手改
            models.append(kilo_model(
                c["id"], "%s (Free)" % c["id"].split("/")[-1],
                supports_images=bool(c.get("images")),
                supports_reasoning=bool(c.get("reasoning")),
                supports_tool=bool(c.get("tools"))))
        else:
            models.append(zen_model(c["id"], bridge_base=base))
        added.append(c["id"])

    bk = backup(path)
    if bk:
        print("\n已备份：%s" % bk)
    save_models(path, models)
    print("已新增 %d 个模型（共 %d 个）。" % (len(added), len(models)))
    print("下一步：python install_free_llms.py --verify    # 验一遍能不能用")
    print("        python install_free_llms.py --bench     # 看谁更快")
    print("提示：新扫到的不在实测清单里，可能不支持工具调用，务必 verify。")
    return 0


def _sync_state_path(path):
    return os.path.join(os.path.dirname(path), ".free-llm-sync-state.json")


def _sync_log(logpath, line):
    try:
        d = os.path.dirname(logpath)
        if d and not os.path.isdir(d):
            os.makedirs(d)
        with open(logpath, "a", encoding="utf-8") as f:
            f.write("%s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), line))
    except OSError:
        pass


def _sync_probe_one(c, rounds, timeout):
    """连测 rounds 轮非流式工具调用，返回 (是否全部通过, 最慢一轮耗时, 说明)。

    用单请求非流式 JSON（与 probe_once 同口径）而非流式首字探测：Kilo 的流式
    首字在拥挤时频繁返回 EMPTY，实测会把刚验证可用的模型误判成挂掉。非流式
    一次请求同时验「能对话 + 能调工具」，更贴近 agent 真实用法，也更稳。
    单次 429/503 在免费池里是常态，任一轮失败即否决；评分取最慢一轮，防止
    偶发快采样把抖动模型捧成第一。
    """
    payload = {
        "model": c["id"],
        "messages": [{"role": "user", "content": "北京天气？用get_weather 工具查"}],
        "tools": TOOLS,
        # 推理模型会先吐 reasoning 吃 token，给足避免截断成无 choices
        "max_tokens": 400 if c.get("reasoning") else 200,
    }
    scores = []
    for r in range(1, rounds + 1):
        t = time.time()
        try:
            st, det, hit = call_tools(c["url"], c["key"], payload, timeout)
        except Exception as e:
            st, det, hit = "ERROR", str(e)[:60], False
        el = time.time() - t
        if st != "OK" or not hit:
            return False, None, "第%d轮：%s %s" % (r, st, str(det)[:50])
        scores.append(el)
    return True, max(scores), "%d/%d轮通过，最慢 %.2fs" % (rounds, rounds, max(scores))


def cmd_bridge_up(args):
    """看门狗入口：确保 Zen 桥接存活并常驻；不扫目录、不实测、不写 models.json。

    Pythonw 无人值守运行，成功拉起时才写一行 bridge_watchdog.log（已存活则静默）。
    """
    log_dir = os.path.dirname(args.models)
    logpath = os.path.join(log_dir, "bridge_watchdog.log")

    def _log(line):
        try:
            with open(logpath, "a", encoding="utf-8") as f:
                f.write("%s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), line))
        except OSError:
            pass

    with ZenBridgeSession(log_dir=log_dir, keep=True) as zen:
        if not zen.base:
            _log("BRIDGE_FAIL 未能拉起 opencode serve + zen_bridge")
            print("[bridge-up] 桥接未能就绪")
            return 1
        if zen.pids:
            _log("BRIDGE_START pid=%s base=%s"
                 % (",".join(str(p) for p in zen.pids), zen.base))
            print("[bridge-up] 已拉起并保留常驻：%s" % zen.base)
        else:
            print("[bridge-up] 桥接已存活：%s" % zen.base)
        return 0


def cmd_sync(args):
    """外层会话：按需拉起 Zen 桥接，默认保留常驻以保证写入的 Zen 模型可用。"""
    keep = not getattr(args, "stop_bridge_after", False)
    with ZenBridgeSession(log_dir=os.path.dirname(args.models), keep=keep) as zen:
        return _cmd_sync_run(args, zen)


def _cmd_sync_run(args, zen):
    """定时自动刷新免 key 免费池：扫目录 -> 两轮实测 -> 稳定才写配置。

    安全闸门：
      1. 只动 is_auto_manageable() 的免 key 条目；自有 key / 付费 / 自建模型永不删。
      2. 单次 429/503 不算数：每个模型连测 --sync-rounds 轮（默认 2），
         全部轮次通过才认定可用；任一失败即否决，不替换也不删除。
      3. 目录拉取失败 / 无候选时直接退出，不动 models.json。
      4. 已装且健康者留任优先，新候选须快至少 --sync-gain 秒才顶替，防反复抖动。
      5. 目标集合与现状一致时零写入，只记日志；有变化才备份并原子写入。
    """
    path = args.models
    logpath = args.sync_log or os.path.join(os.path.dirname(path), "sync.log")
    state_path = _sync_state_path(path)
    top = max(1, args.top or 5)
    rounds = max(1, args.sync_rounds or 2)
    gain = max(0.0, args.sync_gain if args.sync_gain is not None else 1.0)
    timeout = getattr(args, "bench_timeout", 90)
    # 两源（Kilo 14 + Zen 11）混跑时并发 4 会明显推高 Kilo 429，默认降到 3
    jobs = max(1, min(8, args.bench_jobs or 3))

    try:
        st = _load_state(state_path)
    except Exception:
        st = {}
    cooldown = getattr(args, "cooldown", 6.0)
    since_h = (time.time() - st.get("last_sync_ts", 0)) / 3600.0
    if cooldown > 0 and since_h < cooldown and not args.force:
        print("[sync] 距上次同步 %.1fh（冷却 %gh），跳过。要立刻跑加 --force"
              % (since_h, cooldown))
        return 0

    print("=" * 74)
    print("免费模型自动同步（%s）" % time.strftime("%Y-%m-%d %H:%M:%S"))
    print("=" * 74)
    print("配置：%s" % path)
    zen_on = bool(zen.base) and not getattr(args, "no_zen", False)
    print("策略：%s · %d 轮实测 · 留任优先 · 新候选需快 ≥%.1fs · top=%d"
          % ("Kilo + Zen 桥接" if zen_on else "仅 Kilo 免 key 池",
             rounds, gain, top))
    if args.dry_run:
        print("模式：--dry-run（只出结论，不写配置）")

    # 1) 扫目录；失败就整体退出，绝不据此删已装模型
    kilo, err = fetch_kilo_free_models()
    if err or not kilo:
        print("[sync] Kilo 目录不可用（%s）—— 本轮不做任何改动。" % (err or "0 候选"))
        _sync_log(logpath, "SKIP catalog error: %s" % (err or "0 候选"))
        return 1
    print("[sync] Kilo 目录 %d 个免费档" % len(kilo))

    cands = {m["id"]: {
        "src": "Kilo", "id": m["id"], "name": m.get("name"),
        "ctx": m.get("ctx") or 0, "url": KILO_URL, "key": "anonymous",
        "images": bool(m.get("images", False)),
        "tools": bool(m.get("tools", True)),
        "reasoning": bool(m.get("reasoning", False)),
    } for m in kilo}

    # 1b) Zen 目录（经临时桥接）；失败只降级，不影响 Kilo 同步
    zen_count = 0
    if zen_on:
        try:
            _total, zen_free = _zen_fetch_free_catalog()
            for mid in zen_free:
                cands[mid] = {
                    "src": "Zen", "id": mid, "name": None, "ctx": 0,
                    "url": zen.base.rstrip("/") + "/v1/chat/completions",
                    "key": "sk-local", "images": False,
                    "tools": True, "reasoning": False,
                }
            zen_count = len(zen_free)
            print("[sync] Zen 目录 %d 个免费档（经 %s）" % (zen_count, zen.base))
        except Exception as e:
            print("[sync] Zen 目录拉取失败（%s），本轮只测 Kilo" % str(e)[:70])

    # 2) 拆分「受保护条目」与「可自动管理条目」
    existing = load_models(path)
    managed = [m for m in existing if is_auto_manageable(m)]
    managed_ids = {m.get("id") for m in managed}
    protected = [m for m in existing if m.get("id") not in managed_ids]
    # 已装但目录里已消失的也要测一轮，连续 rounds 轮失败才真正剔除
    pool = list(cands.values())
    for m in managed:
        if m.get("id") not in cands:
            pool.append({"src": "Kilo", "id": m.get("id"),
                         "url": m.get("url") or KILO_URL,
                         "key": m.get("apiKey") or "anonymous",
                         "images": bool(m.get("supportsImages")),
                         "tools": True, "reasoning": False})
    print("[sync] 已装：受保护 %d · 免 key %d · 本轮实测 %d"
          % (len(protected), len(managed), len(pool)))

    # 3) 两轮实测（并发）
    ok, rejected = {}, []
    with ThreadPoolExecutor(max_workers=jobs) as ex:
        futs = {ex.submit(_sync_probe_one, c, rounds, timeout): c for c in pool}
        for f in as_completed(futs):
            c = futs[f]
            try:
                stable, score, det = f.result()
            except Exception as e:
                stable, score, det = False, None, str(e)[:60]
            if stable:
                ok[c["id"]] = (c, score)
                print("  [通过] %-44s %s" % (c["id"][:44], det))
            else:
                rejected.append(c["id"])
                print("  [否决] %-44s %s" % (c["id"][:44], det))
            sys.stdout.flush()

    if not ok:
        print("[sync] 本轮没有稳定可用的免 key 模型 —— 不改配置（宁可不动，不可清空）。")
        _sync_log(logpath, "SKIP no stable candidate (%d rejected)" % len(rejected))
        return 2

    # 4) 留任优先 + 明显更快才顶替
    incumbents = sorted(
        [(c, ok[c["id"]][1]) for c in pool
         if c["id"] in managed_ids and c["id"] in ok],
        key=lambda x: x[1])[:top]
    target = list(incumbents)
    challengers = sorted(
        [(c, sc) for cid, (c, sc) in ok.items() if cid not in managed_ids],
        key=lambda x: x[1])
    for c, sc in challengers:
        if len(target) >= top:
            worst = max(target, key=lambda x: x[1])
            if sc >= worst[1] - gain:
                continue
            target.remove(worst)
        target.append((c, sc))
        target.sort(key=lambda x: x[1])
    target_ids = {c["id"] for c, _ in target}

    added = sorted(target_ids - managed_ids)
    removed = sorted(managed_ids - target_ids)
    print("\n[sync] 稳定可用 %d/%d · 目标 %d 个 · 新增 %d · 移出 %d"
          % (len(ok), len(pool), len(target), len(added), len(removed)))
    if added:
        print("  新增：%s" % "、".join(added))
    if removed:
        print("  移出：%s" % "、".join(removed))

    if not added and not removed:
        print("[sync] 与现状一致，配置不动。")
        if not args.dry_run:
            st["last_sync_ts"] = time.time()
            _save_state(state_path, st)
            _sync_log(logpath, "NOCHANGE stable=%d/%d top=%d" % (len(ok), len(pool), top))
        return 0

    if args.dry_run:
        print("[sync] --dry-run：未写入 models.json（受保护 %d 个均不受影响）"
              % len(protected))
        return 0

    by_id = {}
    for c, sc in target:
        if c.get("src") == "Zen":
            by_id[c["id"]] = zen_model(c["id"], bridge_base=zen.base)
        else:
            by_id[c["id"]] = kilo_model(
                c["id"], "%s (Free)" % c["id"].split("/")[-1],
                supports_images=c.get("images", False),
                supports_reasoning=c.get("reasoning", False),
                supports_tool=c.get("tools", True))
    new_models = protected + [by_id[cid] for cid in sorted(target_ids)]
    bk = backup(path)
    save_models(path, new_models)
    st["last_sync_ts"] = time.time()
    st["last_change"] = {"added": added, "removed": removed, "ts": st["last_sync_ts"]}
    _save_state(state_path, st)
    _sync_log(logpath, "CHANGED +%d -%d | +%s | -%s | protected=%d | backup=%s"
              % (len(added), len(removed), ",".join(added) or "-",
                 ",".join(removed) or "-", len(protected),
                 os.path.basename(bk or "")))
    print("[sync] 已写入 %s（共 %d 个，受保护 %d 个照旧）；WorkBuddy 下次启动生效。"
          % (path, len(new_models), len(protected)))
    return 0


def do_uninstall(args):
    path = args.models
    models = load_models(path)
    managed = [m for m in models
               if is_managed(m)]
    managed_ids = set(id(m) for m in managed)
    kept = [m for m in models if id(m) not in managed_ids]

    if not managed:
        print("没有本脚本添加的模型，无需清理。")
        return 0
    if args.dry_run:
        print("--dry-run：将移除 %d 个模型" % len(managed))
        for m in managed:
            print("  [将移除] %s" % m.get("id"))
        return 0

    bk = backup(path)
    save_models(path, kept)

    print("已移除 %d 个模型：" % len(managed))
    for m in managed:
        print("  [已移除] %s" % m.get("id"))
    if bk:
        print("\n备份：%s" % bk)

    if kept:
        print("\n保留的模型（%d 个，由你或其他工具管理）：" % len(kept))
        for m in kept:
            print("  [保留] %s" % m.get("id"))
    else:
        print("\n配置现在是空的。")
    return 0


# ---------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(
        description="一键安装已实测可用的免费 LLM（免key、支持工具调用）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="示例：\n"
               "  python install_free_llms.py                    # 装 + 验证\n"
               "  python install_free_llms.py --zhipu-key sk-or-xxx\n"
               "  python install_free_llms.py --discovery-key sk-xxx  # 装书生 Discovery 免费 512K 梯队\n"
               "  python install_free_llms.py --discover         # 找新免费模型\n"
               "  python install_free_llms.py --discover --install-new\n"
               "  python install_free_llms.py --bench            # 测速排名\n"
               "  python install_free_llms.py --verify --jobs 4  # 并发验证\n"
               "  python install_free_llms.py --report           # 完整体检\n"
               "  python install_free_llms.py --sync            # 自动同步并保留 Zen 桥接常驻\n"
               "  python install_free_llms.py --bridge-up       # 看门狗：确保 Zen 桥接存活（定时任务）\n",
    )
    ap.add_argument("--models", help="models.json 路径（默认自动探测）")
    ap.add_argument("--list", action="store_true", help="列出已配模型")
    ap.add_argument("--top", type=int, default=5,
                    help="只保留/只看性能最好的前 N 个（默认 5）")
    # —— 评测 ——
    ap.add_argument("--verify", action="store_true", help="验证已装模型能否用")
    ap.add_argument("--jobs", type=int, default=3,
                    help="--verify 并发数（默认 3，上限 8）")
    ap.add_argument("--pick", action="store_true",
                    help="测速+验工具，只保留最优的 N 个（--top，默认 5）")
    ap.add_argument("--auto", action="store_true",
                    help="巡检已装模型，掉队了才自动重选（桥接启动时用，轻量）")
    ap.add_argument("--slow-ttft", type=float, default=8.0,
                    help="--auto 的「慢」阈值：首字超过它就算掉队（默认 8 秒）")
    ap.add_argument("--cooldown", type=float, default=6.0,
                    help="--auto 两次全量重选的最小间隔小时数（默认 6，0=不限）")
    ap.add_argument("--min-interval", type=float, default=20.0,
                    help="--auto 两次巡检的最小间隔分钟数（默认 20），防止反复重启时刷请求")
    ap.add_argument("--repick", action="store_true",
                    help="配合 --auto：不管健不健康都重新择优（按钮/手动触发用）")
    ap.add_argument("--bench", action="store_true",
                    help="测速排名（首字延迟/总耗时/字每秒）")
    ap.add_argument("--bench-all", action="store_true",
                    help="配合 --bench：连非托管模型一起测")
    ap.add_argument("--bench-jobs", type=int, default=4,
                    help="--bench 并发数（默认 4，上限 8）")
    ap.add_argument("--bench-timeout", type=int, default=90,
                    help="--bench 单模型超时秒数（默认 90）")
    ap.add_argument("--bench-tool", action="store_true",
                    help="配合 --bench：额外测工具调用耗时")
    ap.add_argument("--bench-json", help="配合 --bench：结果写入该 JSON 文件")
    # —— 查找 ——
    ap.add_argument("--discover", action="store_true",
                    help="多源扫描免费模型（Kilo + Zen + 本地桥接）")
    ap.add_argument("--install-new", action="store_true",
                    help="配合 --discover：把新发现的装上")
    ap.add_argument("--bench-new", action="store_true",
                    help="配合 --discover：对新发现的先测速再决定装不装")
    ap.add_argument("--refresh", action="store_true",
                    help="旧名，等价于 --discover --install-new")
    # —— 其它 ——
    ap.add_argument("--report", action="store_true",
                    help="一轮完整体检：验证 + 测速 + 扫描（适合定时任务）")
    ap.add_argument("--probe-foreign", action="store_true",
                    help="只探测国外平台网络可达性（不拉清单）")
    ap.add_argument("--uninstall", action="store_true", help="移除本脚本添加的模型")
    ap.add_argument("--watch", action="store_true",
                    help="定期探测模型状态，变化时报告（Ctrl+C 退出）")
    ap.add_argument("--watch-interval", type=int, default=1800,
                    help="watch 轮询间隔秒数（默认 1800=30 分钟，最小 60）")
    ap.add_argument("--watch-rounds", type=int, default=0,
                    help="watch 跑几轮后退出（0=一直跑）")
    ap.add_argument("--watch-gap", type=float, default=2.0,
                    help="watch 每轮内各模型之间的间隔秒数（默认 2）")
    ap.add_argument("--watch-log", help="变化日志文件路径（默认与配置同目录）")
    ap.add_argument("--sync", action="store_true",
                    help="自动同步免 key 免费池：扫目录+两轮实测，稳定更优才写配置（适合定时任务）")
    ap.add_argument("--sync-log", help="同步变更日志路径（默认与配置同目录 sync.log）")
    ap.add_argument("--sync-rounds", type=int, default=2,
                    help="--sync 每模型连测轮数（默认 2，任一轮失败即否决）")
    ap.add_argument("--sync-gain", type=float, default=1.0,
                    help="--sync 新候选顶替已装模型所需的最小提速秒数（默认 1.0）")
    ap.add_argument("--no-zen", action="store_true",
                    help="--sync 不拉起 Zen 桥接，只同步 Kilo 免 key 池")
    ap.add_argument("--keep-bridge", action="store_true",
                    help="兼容旧参数：桥接默认已常驻，无需再传")
    ap.add_argument("--stop-bridge-after", action="store_true",
                    help="--sync 结束后逆序停掉 Zen 桥接（默认保留常驻）")
    ap.add_argument("--bridge-up", action="store_true",
                    help="看门狗：只确保 Zen 桥接存活并常驻，不扫目录不写配置（适合高频定时任务）")
    ap.add_argument("--dry-run", action="store_true", help="只看要做什么，不写文件")
    ap.add_argument("--force", action="store_true", help="覆盖同 id 的现有配置")
    ap.add_argument("--zhipu-key", help="智谱 BigModel Key（安装 GLM 永久免费梯队）")
    ap.add_argument("--discovery-key", help="书生 Discovery Key（安装 512K 免费梯队，可从 models.json 读回）")
    ap.add_argument("--deepseek-key", help="DeepSeek Key（注意是付费的）")
    args = ap.parse_args()

    socket.setdefaulttimeout(60)
    if not args.models:
        args.models = find_models_path()

    if args.list:
        return cmd_list(args)
    if args.auto:
        return cmd_auto(args)
    if args.pick:
        return cmd_pick(args)
    if args.verify:
        return do_verify(args)
    if args.bench or args.bench_all:
        return cmd_bench(args)
    if args.discover or args.refresh:
        if args.refresh and not args.discover:
            print("（--refresh 已并入 --discover，这里按 --discover --install-new 处理）\n")
            args.install_new = True
        return cmd_discover(args)
    if args.report:
        return do_report(args)
    if args.probe_foreign:
        probe_foreign()
        return 0
    if args.uninstall:
        return do_uninstall(args)
    if args.watch:
        return do_watch(args)
    if args.bridge_up:
        return cmd_bridge_up(args)
    if args.sync:
        return cmd_sync(args)

    rc = do_install(args, build_targets(args))
    if rc or args.dry_run:
        return rc

    print("=" * 78)
    print("开始实测验证（这一步能挡住「标 free 但实际不可用」）\n")
    vrc = do_verify(args)
    if vrc == 0:
        print("\n全部可用。在 WorkBuddy 模型列表里即可选择。")
        print("建议日常用 GLM-4-Flash（永久免费最稳）或 kilo-auto/free（免 key）。")
    else:
        print("\n部分模型未通过。可用 --list 查看，"
              "或等高峰过后重跑 --verify 再判断。")
    return vrc


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        eprint("\n已中断")
        sys.exit(130)
