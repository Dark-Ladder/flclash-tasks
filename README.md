# flclash-tasks

FlClash 用的 fmz200 定时任务 + 广告拦截插件（Loon 插件格式），由 GitHub Actions 定时从上游同步并自动生成。

## FlClash 导入地址

定时任务：

```
https://raw.githubusercontent.com/Dark-Ladder/flclash-tasks/main/fmz200-tasks.plugin
```

广告拦截（已修复 B 站 PCDN 视频被误杀）：

```
https://raw.githubusercontent.com/Dark-Ladder/flclash-tasks/main/fmz200-blockAds.plugin
```

在 FlClash → MITM → 模块 → 通过 URL 导入。导入后模块详情页的“参数”里会显示每个任务的独立开关（来自 `[Argument]`）。如果你之前用的是上游的 `blockAds.plugin`，请把模块 URL 改成上面的 `fmz200-blockAds.plugin`，这样自动更新时不会把本地修复覆盖掉。

## 开启/关闭任务

有两种方式：

1. **FlClash 界面里直接切开关**：模块详情页的“参数”列表（`xxx-脚本开关`），即时生效。
2. **改 `enabled.txt` 改默认值**：每行写一个任务 tag，提交后 Actions 自动重新生成插件，把对应开关默认值设为 `true`，未列出的保持 `false`。

`enabled.txt` 示例：

```
阿里云盘签到
微博每日签到
每天60s读懂世界
```

## 自动更新机制

- `.github/workflows/sync.yml` 每 6 小时拉取一次 `fmz200/wool_scripts` 的 `Loon/script/tasks.scripts` 和 `Loon/plugin/blockAds.plugin`；
- `build.py` 生成 `[Argument]` 开关（`switch,false,true`）+ Loon Script v2 语法的 `[Script]` 行，通过 `enable=${task_N_enable}` 绑定；
- 自动附带 `[MITM] hostname = auth.alipan.com, auth.aliyundrive.com`，用于配合 cookies 模块抓取阿里云盘凭证；
- 生成 `fmz200-blockAds.plugin` 时，在 `[Rule]` 的 `DEST-PORT,4480/4483/9102,REJECT-NO-DROP` 前插入 `DOMAIN-SUFFIX,mountaintoys.cn,DIRECT`，避免 B 站 PCDN 视频流（`*.edge.mountaintoys.cn:4483`）被误杀而停在 `00:00/00:00`；
- 也支持在 Actions 页面手动点击 `Run workflow`。

> 公开仓库，请勿存放 Cookie / Token / 密码。Cookie 抓取仍由本地 `cookies.plugin`（用完即关）负责。