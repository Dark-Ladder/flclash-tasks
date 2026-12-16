# flclash-tasks

FlClash 用的 fmz200 定时任务插件（Loon 插件格式），由 GitHub Actions 定时从上游同步并自动生成。

## FlClash 导入地址

```
https://raw.githubusercontent.com/Dark-Ladder/flclash-tasks/main/fmz200-tasks.plugin
```

在 FlClash → MITM → 模块 → 通过 URL 导入。之后更新模块即可拉取最新版本。

## 开启/关闭任务

编辑 `enabled.txt`，每行写一个任务 tag（与 `fmz200-tasks.plugin` 中 `tag=` 后面的名字一致），提交后 Actions 会自动重新生成插件并把该任务改为 `enable=true`；没有列出的任务保持 `enable=false`。

示例：

```
阿里云盘签到
微博每日签到
每天60s读懂世界
```

## 自动更新机制

- `.github/workflows/sync.yml` 每 6 小时拉取一次 `fmz200/wool_scripts` 的 `Loon/script/tasks.scripts`；
- 由 `build.py` 补上 `[Script]` 段、按 `enabled.txt` 设置开关并覆盖 `fmz200-tasks.plugin`；
- 也支持在 Actions 页面手动点击 `Run workflow`。

> 公开仓库，请勿存放 Cookie / Token / 密码。Cookie 抓取仍由本地 `cookies.plugin`（用完即关）负责。