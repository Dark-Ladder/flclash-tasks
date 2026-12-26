#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 fmz200/wool_scripts 拉取 Loon 定时任务列表，包装成 FlClash 可导入的 Loon 插件。

生成内容：
- [Argument] 每个任务一个 switch 开关（默认值来自 enabled.txt）
- [Script] 使用 Loon 3.5.1+ Script v2 语法，通过 enable=${task_N_enable} 绑定开关
"""
import os
import re
import sys
import urllib.request

UPSTREAM_URL = os.environ.get(
    "UPSTREAM_URL",
    "https://raw.githubusercontent.com/fmz200/wool_scripts/main/Loon/script/tasks.scripts",
)
ENABLED_FILE = "enabled.txt"
OUTPUT_FILE = "fmz200-tasks.plugin"

# 广告拦截模块：上游 blockAds.plugin 的 [Rule] 里硬编码了
# DEST-PORT,4480/4483/9102,REJECT-NO-DROP，会拦截 B 站 PCDN 视频流
# （例如 *.edge.mountaintoys.cn:4483），导致部分视频停在 00:00/00:00。
# 同步上游时在端口拒绝规则前插入一条域名放行规则，避免视频被误杀。
BLOCKADS_UPSTREAM_URL = os.environ.get(
    "BLOCKADS_UPSTREAM_URL",
    "https://raw.githubusercontent.com/fmz200/wool_scripts/main/Loon/plugin/blockAds.plugin",
)
BLOCKADS_OUTPUT_FILE = "fmz200-blockAds.plugin"
BLOCKADS_ALLOW_RULE = "DOMAIN-SUFFIX,mountaintoys.cn,DIRECT"
BLOCKADS_PCDN_PORT_RE = re.compile(
    r"^\s*(?:DEST|DST)-PORT\s*,\s*(?:4480|4483|9102)\s*,", re.IGNORECASE
)

HEADER_PREFIX = """#!name=fmz200定时任务合集(FlClash)
#!desc=由 GitHub Actions 自动同步 fmz200/wool_scripts 的 tasks.scripts，每个任务带独立开关
#!author=奶思
#!homepage=https://github.com/fmz200/wool_scripts
#!icon=https://raw.githubusercontent.com/fmz200/wool_scripts/main/icons/author/NaiSi_01.png
#!raw-url=https://github.com/fmz200/wool_scripts/raw/main/Loon/script/tasks.scripts
#!tg-channel=https://t.me/inaisi
# 本文件由 build.py 自动生成，请勿直接编辑。
# FlClash 中每个任务显示为“参数”里的一个开关；默认值来自 enabled.txt。
[Argument]
"""

HEADER_SCRIPTS = """[Script]
"""

# 任务插件只生成 cron 任务，不需要 MITM 解密任何 App 的 HTTPS 流量。
# 不要把 cookies.plugin 的整份 [MITM] hostname 复制过来：其中包含 *.bilibili.com 等通配符，
# 启用任务模块后会触发 B 站 App 的 TLS 解密/证书固定冲突，导致视频无法正常播放。
# Cookie/Token 抓取域名由 cookies.plugin 自己维护，这里只保留阿里云盘 token 域名作为最小兜底。
def collect_mitm_hostnames() -> list:
    return ["auth.alipan.com", "auth.aliyundrive.com"]


CRON_RE = re.compile(r'^\s*cron\s+"([^"]+)"\s+(.*)$')
SCRIPT_PATH_RE = re.compile(r'script-path\s*=\s*([^,\s]+)')
TAG_RE = re.compile(r'tag\s*=\s*([^,]+)')
TIMEOUT_RE = re.compile(r'timeout\s*=\s*(\d+)')


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "flclash-tasks-builder/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8-sig")


def load_enabled() -> set:
    if not os.path.exists(ENABLED_FILE):
        return set()
    result = set()
    with open(ENABLED_FILE, "r", encoding="utf-8-sig") as f:
        for raw in f:
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            result.add(line)
    return result


def build_block_ads_plugin() -> None:
    """同步上游 blockAds.plugin，并在 PCDN 端口拦截前放行 B 站 PCDN 媒体域名。"""
    src = fetch(BLOCKADS_UPSTREAM_URL)
    lines = src.splitlines()

    already_allowed = any(line.strip() == BLOCKADS_ALLOW_RULE for line in lines)
    if already_allowed:
        out = src if src.endswith("\n") else src + "\n"
        status = "already has allow rule"
    else:
        in_rules = False
        insert_at = None
        for i, line in enumerate(lines):
            stripped = line.strip()
            if stripped.startswith("[") and stripped.endswith("]"):
                in_rules = stripped.lower() == "[rule]"
                continue
            if in_rules and BLOCKADS_PCDN_PORT_RE.match(line):
                insert_at = i
                break

        if insert_at is None:
            out = src if src.endswith("\n") else src + "\n"
            status = "WARN: DEST-PORT 4480/4483/9102 rule not found; copied upstream unchanged"
        else:
            lines[insert_at:insert_at] = [
                "# FlClash fix: allow Bilibili PCDN media on mountaintoys.cn before DEST-PORT reject rules",
                BLOCKADS_ALLOW_RULE,
            ]
            out = "\n".join(lines) + "\n"
            status = f"inserted allow rule before line {insert_at + 1}"

    with open(BLOCKADS_OUTPUT_FILE, "w", encoding="utf-8", newline="\n") as f:
        f.write(out)
    print(f"wrote {BLOCKADS_OUTPUT_FILE}: {len(out.splitlines())} lines, {status}")


def main() -> int:
    enabled = load_enabled()
    src = fetch(UPSTREAM_URL)

    arg_lines = []
    script_lines = []
    tags = []
    tag_counts = {}
    idx = 0

    for raw in src.splitlines():
        if not raw.lstrip().startswith("cron "):
            continue
        m = CRON_RE.match(raw.strip())
        if not m:
            continue
        expr, rest = m.group(1), m.group(2)
        # 兼容上游偶发缺少 script-path= 前缀的行
        if "script-path=" not in rest:
            rest = re.sub(r'^(https?://\S+)', r'script-path=\1', rest.strip(), count=1)
        pm = SCRIPT_PATH_RE.search(rest)
        tm = TAG_RE.search(rest)
        if not pm or not tm:
            continue
        script_path = pm.group(1)
        tag = tm.group(1).strip()
        tmo = TIMEOUT_RE.search(rest)
        timeout = tmo.group(1) if tmo else "300"

        idx += 1
        arg = f"task_{idx}_enable"
        tag_counts[tag] = tag_counts.get(tag, 0) + 1
        label = f"{tag}-脚本开关"
        if tag_counts[tag] > 1:
            label = f"{tag}-{tag_counts[tag]}-脚本开关"

        is_enabled = tag in enabled
        # 沿用 blockAds.plugin 在 FlClash 中可正确渲染的写法：switch,<默认值>,<另一值>,tag=...
        default_pair = "true,false" if is_enabled else "false,true"
        arg_lines.append(f"{arg} = switch,{default_pair},tag={label}")
        script_lines.append(
            f'cron "{expr}" then script("{script_path}") with enable=${{{arg}}}, tag="{tag}", timeout={timeout}'
        )
        tags.append(tag)

    mitm_hosts = collect_mitm_hostnames()
    os.makedirs(os.path.dirname(OUTPUT_FILE) or ".", exist_ok=True)
    with open(OUTPUT_FILE, "w", encoding="utf-8", newline="\n") as f:
        f.write(HEADER_PREFIX)
        f.write("\n".join(arg_lines))
        f.write("\n")
        f.write(HEADER_SCRIPTS)
        f.write("\n".join(script_lines))
        f.write("\n\n[MITM]\nhostname = ")
        f.write(", ".join(mitm_hosts))
        f.write("\n")

    unknown = sorted(t for t in enabled if t not in set(tags))
    if unknown:
        print("[warn] enabled.txt 中这些 tag 在任务列表中不存在: " + ", ".join(unknown))

    print(f"wrote {OUTPUT_FILE}: {len(script_lines)} tasks, enabled={len(enabled & set(tags))}")
    build_block_ads_plugin()
    return 0


if __name__ == "__main__":
    sys.exit(main())