# T3 Codex Sidebar · macOS

在 T3 Code 左侧栏底部显示 Codex 的 5 小时和每周剩余额度。每行一条 4 px 细进度条，右侧显示剩余百分比。支持浅色和深色模式。

```text
Codex 5h剩余   ━━━━━━━━━━━━━━━─────   75%
Codex 周剩余   ━━━━────────────────   20%
```

以上为示例。可用窗口与数值取自本机 T3 的额度缓存。这个项目是独立的主题扩展，无需悬浮窗或修改 T3 应用包。

## 安装

需要 macOS、可用的 `/usr/bin/python3`（Python 3.9+）和安装在 `~/.t3/bin/t3` 的 T3 Code CLI。CLI 须支持 `usage limits`、`theme show`、`theme set` 和 `theme clear`。使用默认 T3 数据目录。

安装会将 T3 的环境主题设为 `codex-sidebar`，影响这台 Mac 上的 T3 桌面端和本机 T3 提供的网页端。如果已有环境主题、同名主题文件或旧版安装，安装程序会停止，避免覆盖。与其他占用同一环境主题的侧栏扩展不能同时启用。

```sh
git clone https://github.com/WuYtUgXw/t3-codex-sidebar-macos.git
cd t3-codex-sidebar-macos
./install.command
```

也可以下载仓库 ZIP，解压后在该目录运行 `sh install.command`。请在已登录桌面的当前用户下安装，无需 sudo。脚本将运行所需文件复制到 `~/.t3/tools/codex-sidebar/`，并在 `~/Library/LaunchAgents/` 注册 `local.t3.codex-sidebar.plist`。安装后可移除下载的源码副本。

## 工作方式

- 用户登录时启动，之后每 60 秒检查一次。缓存更新时间由 T3 决定。显示内容不变时跳过主题写入。切换环境主题或手动编辑已发布的主题后，脚本会跳过更新。
- 按 T3 返回的顺序选择首个含受支持窗口的 Codex 账号。只显示该账号提供的窗口，保留 0%。剩余 ≤ 25% 为橙色，≤ 10% 为红色。
- 缺失时显示「—」，超过 30 分钟或缺少检查时间时标注「上次」，过了重置时间则显示「待刷新」。
- 更新脚本只通过本机 CLI 读取额度，不自行连接外部服务或读取密钥。生成的主题包含额度百分比。能查看此主题的客户端也能看到这些数值。
- 依赖 T3 的主题输出格式及侧栏 CSS 选择器。升级 T3 后若显示异常，可先检查下列命令。

```sh
~/.t3/bin/t3 theme show
launchctl print "gui/$(id -u)/local.t3.codex-sidebar"
# 手动检查并在额度变化时刷新
/usr/bin/python3 -B ~/.t3/tools/codex-sidebar/update.py
```

## 卸载

```sh
sh ~/.t3/tools/codex-sidebar/uninstall.command
```

卸载会停止定时任务，移除未被修改的扩展主题和运行文件，保留 `theme-before.txt` 作为原状态记录。如果扩展仍在使用，卸载会切回 T3 内置的 `t3-code` 并清除环境主题设置。如果已选择其他主题，则保留当前选择。

## 测试

```sh
/usr/bin/python3 -B -m unittest -v
```

测试使用模拟额度与临时目录，不需要真实账号，不会注册系统任务。
