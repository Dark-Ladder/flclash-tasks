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
COOKIES_PLUGIN_URL = os.environ.get(
    "COOKIES_PLUGIN_URL",
    "https://raw.githubusercontent.com/fmz200/wool_scripts/main/Loon/plugin/cookies.plugin",
)
ENABLED_FILE = "enabled.txt"
OUTPUT_FILE = "fmz200-tasks.plugin"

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

# 任务插件也需要一份 MITM hostname 白名单：与 cookies.plugin 的 [MITM] hostname 合并，
# 再兜底加入阿里云盘 token 域名，避免 cookies 插件关闭后抓取域名缺失。
def collect_mitm_hostnames() -> list:
    hosts = ["auth.alipan.com", "auth.aliyundrive.com"]
    try:
        text = fetch(COOKIES_PLUGIN_URL)
    except Exception as exc:  # 拉取失败时不阻塞任务插件生成
        print(f"[warn] 拉取 cookies.plugin 的 MITM hostname 失败，仅保留默认域名: {exc}")
        return hosts
    in_mitm = False
    for raw in text.splitlines():
        line = raw.strip()
        if line.lower() == "[mitm]":
            in_mitm = True
            continue
        if in_mitm and line.startswith("["):
            break
        if in_mitm and line.lower().startswith("hostname"):
            value = line.split("=", 1)[1] if "=" in line else ""
            for host in value.split(","):
                host = host.strip()
                if host and host not in hosts:
                    hosts.append(host)
    return hosts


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
    return 0


if __name__ == "__main__":
    sys.exit(main())