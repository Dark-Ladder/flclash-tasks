#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 fmz200/wool_scripts 拉取 Loon 定时任务列表，包装成 FlClash 可导入的 Loon 插件。

启用/关闭任务：编辑仓库根目录的 enabled.txt（一行一个任务 tag）。
未在 enabled.txt 中出现的任务一律 enable=false。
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

HEADER = """#!name=fmz200定时任务合集(FlClash)
#!desc=由 GitHub Actions 自动同步 fmz200/wool_scripts 的 tasks.scripts，并按 enabled.txt 开启指定任务
#!author=奶思
#!homepage=https://github.com/fmz200/wool_scripts
#!icon=https://raw.githubusercontent.com/fmz200/wool_scripts/main/icons/author/NaiSi_01.png
#!raw-url=https://github.com/fmz200/wool_scripts/raw/main/Loon/script/tasks.scripts
#!tg-channel=https://t.me/inaisi
# 本文件由 build.py 自动生成，请勿直接编辑。
# 任务开关：编辑 enabled.txt（一行一个任务 tag），提交后 Actions 会自动重新生成本插件。
[Script]
"""

CRON_RE = re.compile(r'^\s*cron\s+"([^"]+)"\s+(.*)$')
TAG_RE = re.compile(r'tag\s*=\s*([^,]+)')
ENABLE_RE = re.compile(r'enable\s*=\s*(true|false)')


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


def normalize_cron_line(line: str, enabled: set) -> str:
    line = line.strip()
    m = CRON_RE.match(line)
    if not m:
        return line

    # 修复上游偶发缺失 script-path= 前缀的行
    if "script-path=" not in line:
        line = re.sub(r'(cron\s+"[^"]+"\s+)(https?://\S+)', r'\1script-path=\2', line, count=1)

    tm = TAG_RE.search(line)
    tag = tm.group(1).strip() if tm else ""
    is_enabled = "true" if tag and tag in enabled else "false"

    if ENABLE_RE.search(line):
        line = ENABLE_RE.sub(f"enable={is_enabled}", line, count=1)
    else:
        line = line + f", enable={is_enabled}"
    return line


def main() -> int:
    enabled = load_enabled()
    src = fetch(UPSTREAM_URL)
    out_lines = []
    tags = []
    for raw in src.splitlines():
        if raw.lstrip().startswith("cron "):
            line = normalize_cron_line(raw, enabled)
            out_lines.append(line)
            m = TAG_RE.search(line)
            if m:
                tags.append(m.group(1).strip())

    with open(OUTPUT_FILE, "w", encoding="utf-8", newline="\n") as f:
        f.write(HEADER)
        f.write("\n".join(out_lines))
        f.write("\n")

    unknown = sorted(t for t in enabled if t not in set(tags))
    if unknown:
        print("[warn] enabled.txt 中这些 tag 在任务列表中不存在: " + ", ".join(unknown))

    print(f"wrote {OUTPUT_FILE}: {len(out_lines)} tasks, enabled={len(enabled & set(tags))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())