# HC 发布运维 · Releases 统计 / 自动发布通知 / 独立状态页

状态：2026-12-22 本地已生成并测试；**尚未上传到 GitHub/Gitee，所以线上页面、Actions、统计链接还没有生效。**

## 目录

- `scripts/channel_health.py`：三路更新源心跳（HTTP、JSON、是否达到期望版本），不下载 zip。
- `scripts/release_stats.py`：GitHub Releases API 下载次数快照，写入 `docs/status/stats.json`。
- `scripts/verify_release.py`：发布前检查 zip 的 sha256、version.json、签名清单的版本/文件数。
- `scripts/notify_feishu.py`：飞书自定义机器人通知；webhook 只从环境变量 `HC_FEISHU_WEBHOOK` 读，不写文件。
- `docs/status/index.html`：独立静态状态页（GitHub Pages 数据源 `docs/`），无外部脚本。
- `.github/workflows/channel-health.yml`：每15分钟自动跑心跳+统计，提交 `docs/status/*.json`，部署 Pages，并在异常时通知飞书。
- `.github/workflows/release-publish.yml`：推送 `v*` tag 时校验 zip 并创建 GitHub Release，发布/失败通知飞书。
- `docs/status/health.json`、`stats.json`：2026-12-22 本地实测数据，供审阅；当前不是线上实时值。

## 必须先完成的登录/上传

1. 在一个有写权限的 GitHub 账号登录，创建/使用公开仓库 `jishangfc/haochen-update`，把本目录文件放进仓库（含 `version.txt`、`update_url.txt`、`scripts/`、`docs/`、`.github/`）。仓库 Settings → Pages → Source 选 **GitHub Actions**。
2. 把已签名交付物复制到仓库：`releases/v27.5.2/haochen_v27.5.2.zip` 和 `releases/v27.5.2/version.json`（并提交 `update_manifest.json`）。向仓库推 `v27.5.2` tag 触发 `release-publish.yml`。
3. 把仓库根 `version.json` 更新为27.5.2并保持 zip 同名；否则线上心跳仍会报旧26.5.2。
4. 在 GitHub repo Secrets 加 `HC_FEISHU_WEBHOOK`（飞书群自定义机器人地址）才会实际发通知；没设置脚本只打印 skipped。
5. Gitee 同步上传同名 zip/version.json；Gitee 不一定自动运行 GitHub Actions，可由本机计划任务定时运行 `channel_health.py` 作为独立监测，或配置 Gitee Go 等价任务。
6. 自有服务器需要 HTTPS 的版本文件/zip（路径由服务器部署确认）；目前 `update_url.txt` 仍只有 jsdelivr / GitHub raw / Gitee 三路，未凭空改地址。

## 本地怎么验证

```
python scripts/channel_health.py --expected 27.5.2 --out docs/status/health.json
python scripts/release_stats.py --out docs/status/stats.json
python scripts/verify_release.py --zip releases/v27.5.2/haochen_v27.5.2.zip --version-json releases/v27.5.2/version.json --expected-tag v27.5.2
python -m http.server 8765 -d docs/status   # 浏览器看 http://127.0.0.1:8765/
```

## 已知限制

- 下载数=None 只来自 GitHub Releases API，包含重复、机器人和人工点击，不等于独立用户数。Gitee 公开接口没有同等下载统计，不用它伪造数字。
- GitHub Actions 的自动构建只能在签名密钥安全留在本机的前提下做“校验、打包、发布、通知”；私钥/管理员token不能放进公开仓库。当前 `release-publish.yml` 是自动校验+发布，不替代本地签名构建。
- 定时心跳脚本是通道可用性判断，不代表包一定可下载；下载 zip 的 sha 校验要在客户端更新器做。部署后需继续观察 Actions 与 Pages 是否成功，当前尚未上线。
