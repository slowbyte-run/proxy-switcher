# proxy-switcher

**中文** | [English](README_EN.md)

[![Version](https://img.shields.io/badge/version-0.1.0-orange)](https://github.com/slowbyte-run/proxy-switcher)

`proxysw` 是给 [niri](https://github.com/niri-wm/niri) 用户用的 HTTP/HTTPS 代理配置开关。FlClash 等客户端的「系统代理」开关可能只改 GNOME 或 KDE 的桌面设置，留在 shell、npm 或 Docker 里的代理配置还得另行处理。`proxysw` 可以一次切换这些配置，也可以只改其中一处，并保留首次切换前的快照。

请先启动自己的代理客户端。`proxysw` 只管理配置，不启动或停止代理服务。

## 安装

需要 Linux、Bash 和 Python 3.11+。从仓库直接运行，无需构建或安装 Python 包：

```bash
git clone https://github.com/slowbyte-run/proxy-switcher.git
cd proxy-switcher
export PATH="$PWD/bin:$PATH"
proxysw --version
```

这条 `export` 只对当前 shell 生效。也可以在仓库目录下创建符号链接，前提是 `~/.local/bin` 已加入 `PATH`：

```bash
mkdir -p ~/.local/bin
ln -s "$PWD/bin/proxysw" ~/.local/bin/proxysw
```

启动器会沿符号链接找到仓库，移动仓库后需更新链接。命令名用 `proxysw`，以免和 `libproxy` 的 `proxy` 冲突（[ADR 0005](docs/adr/0005-command-name-is-proxysw.md)）。

## 第一次切换

先查看配置状态和端口，再预览改动。默认端点是 `http://127.0.0.1:7890`；如果你的代理监听别的地址，先修改[配置](#配置)。

```bash
proxysw status --check
proxysw on --dry-run
```

`status` 读的是配置文件，`--check` 只测试端点能否建立 TCP 连接，不能确认代理是否能转发请求。`--dry-run` 不写盘。

确认后可用 `proxysw on` 开启全部受管配置。只想试终端里的代理，可以先切换 `shell`，再把设置加载到当前的 Bash 或 Zsh：

```bash
proxysw on shell && eval "$(proxysw env)"
```

关闭并更新当前 shell：

```bash
proxysw off shell && eval "$(proxysw env)"
```

`on` 和 `off` 只修改文件，已经运行的进程不会自动换环境。`env` 根据 `shell` 载体的状态和本次命令的端点生成语句；如果开启时临时用了 `--proxy`，生成语句时也要传同一个端点。fish 用户用 `eval (proxysw env --shell fish | string collect)`，工具不会写 `config.fish`（[ADR 0006](docs/adr/0006-fish-is-not-a-managed-carrier.md)）。

## 受管配置

每一处配置称为一个「载体」。表中路径使用默认位置；niri 和 pnpm 跟随 `$XDG_CONFIG_HOME`，Docker 跟随 `$DOCKER_CONFIG`（若已设置）。

| 载体 | 修改位置 | 影响范围 |
| --- | --- | --- |
| `niri` | `~/.config/niri/config.kdl` 的 `environment {}` | niri 之后启动的进程，例如 GUI 应用 |
| `shell` | `~/.bashrc` 或 `~/.zshrc` 中带标记的片段 | 读取该 rc 文件的交互式 shell，以及从中启动的 `git`、`curl` 等 |
| `npm` | `~/.npmrc` 的 `proxy`、`https-proxy` 和 `noproxy` | npm、Yarn Classic |
| `pnpm` | `~/.config/pnpm/config.yaml` 的 `httpProxy`、`httpsProxy` 和 `noProxy` | pnpm |
| `ssh` | `~/.ssh/config` 的 `github.com` 主机块中的 `ProxyCommand` | GitHub SSH；开启后连接需要 `ncat`，关闭后直连 |
| `docker` | `~/.docker/config.json` 的 `proxies.default.httpProxy` 和 `httpsProxy` | 新建容器和构建；保留 `noProxy`、`auths` 和各 daemon 的专用条目 |
| `docker-daemon` | `/etc/docker/daemon.json`，只读 | daemon 的代理，例如 `docker pull` 和 `docker push` |

交互式 shell 会覆盖从 niri 继承的代理变量，所以只开 `niri`、关掉 `shell` 时，从该 shell 启动的程序仍会走无代理环境。`shell` 按 `$SHELL` 选 rc 文件：Bash 用 `~/.bashrc`，其余回退到 `~/.zshrc`。两个载体开启时都写入 `NODE_USE_ENV_PROXY=1`；关闭 `shell` 时只取消六个代理变量，不取消用户可能自行设置的 Node 开关（[ADR 0004](docs/adr/0004-node-fetch-flag-on-only.md)）。

写入 niri 配置后，工具尝试调用 `niri msg action load-config-file`。如果重载失败或找不到 `niri`，文件仍已写入，`status` 会提示尚未重载。通过已运行的 DMS 启动器打开应用时，可能需要先重启 DMS，才能让新应用继承更新后的环境。

## 配置

配置文件为 `$XDG_CONFIG_HOME/proxy-switcher/config.toml`，通常是 `~/.config/proxy-switcher/config.toml`。不创建文件也可使用默认值。示例：

```toml
endpoint = "http://127.0.0.1:7890"
no_proxy = "localhost,127.0.0.1,::1"
# container_endpoint = "http://172.17.0.1:7890"
exclude = ["ssh"]
```

| 键 | 默认值 | 用途 |
| --- | --- | --- |
| `endpoint` | `http://127.0.0.1:7890` | 宿主机使用的代理端点，接受 `http://` URL |
| `no_proxy` | `localhost,127.0.0.1,::1` | 逗号分隔的代理例外；各客户端对 CIDR 的解释不保证一致 |
| `container_endpoint` | 未设置 | 手动指定容器内可达的 `http://` 端点 |
| `exclude` | `[]` | 跳过指定载体，即使在命令中显式选中也不会修改 |

容器里的 `127.0.0.1` 指向容器自身。未设置 `container_endpoint` 时，`docker` 载体会把回环端点改用默认 bridge 的网关。查不到网关就跳过该载体并给出警告。用 rootless Docker 或自定义网络时，可填写容器实际能访问的端点。即使找到了网关，也得确保代理服务在该地址上可达。详见 [Docker 载体设计](docs/adr/0009-docker-client-is-a-carrier-with-a-container-endpoint.md)。

## 命令参考

| 命令 | 行为 |
| --- | --- |
| `proxysw on [载体...]` | 开启；不指定载体时选中全部受管载体 |
| `proxysw off [载体...]` | 关闭所选载体的代理配置 |
| `proxysw toggle [载体...]` | 所选载体全为 `on` 时一起关闭，否则一起开启 |
| `proxysw restore [载体...]` | 恢复所选载体首次切换前的文件内容 |
| `proxysw status` | 查看各载体状态；`--short` 只显示载体和状态，`--require-up` 自动探测端口，探测失败时退出 `1` |
| `proxysw env` | 生成当前 shell 可执行的语句；`--shell` 可选 `bash`、`zsh` 或 `fish`，省略时按 `$SHELL` 推断 |
| `proxysw tui [on\|off\|toggle]` | 打开选择器，默认动作是 `toggle` |

`--proxy <url>` 为本次命令指定端点，不修改 TOML。切换和恢复命令支持 `--dry-run`（预览）、`-v` / `--verbose`（显示处理细节）和 `--force`（忽略冲突）。完整参数见 `proxysw --help`。

非交互命令支持 `--json`。例如 `proxysw status --json` 查看状态，`proxysw on --dry-run --json` 获取计划；实际写入使用同一结构，以 `dry_run` 区分。JSON 文档带 `schema`（当前为 `2`），适合交给状态栏或脚本读取。`--json` 不能与 `--short` 或 `--verbose` 同用。

退出码：`0` 成功，`1` 冲突或执行失败，`2` 用法错误。

### 关闭和恢复

`off` 按载体规则移除代理设置；`restore` 将快照里的原始文件逐字节写回。如果切换前文件就配置了代理，恢复后那个代理会回来。如果原本没有该文件，恢复会删除它。可以先用 `proxysw restore --dry-run` 检查范围。

清单 `manifest.json` 和快照目录 `snapshots/` 都在 `$XDG_STATE_HOME/proxy-switcher/`（通常是 `~/.local/state/proxy-switcher/`）。快照保存整份原始文件。检测到外部修改时，工具默认不写入；确认可以覆盖后再用 `--force`。Docker 的冲突检测只比较两个受管代理键，但 `restore docker` 仍恢复整份文件，可能覆盖后来更新的登录信息。

切换命令通过锁排队（默认等待至多 5 秒），每个文件独立原子写入。多载体操作中断后，用 `proxysw status` 确认哪些配置已改动。见 [关闭与恢复的语义](docs/adr/0003-off-renders-no-proxy-restore-recovers.md) 和[切换锁](docs/adr/0007-switch-is-a-locked-transaction.md)。

### 交互式选择器

在交互式终端里运行 `proxysw tui`，或用 `proxysw tui off` 固定动作。用 Tab 多选、Ctrl-A 全选，按 Enter 查看变更并确认；Esc 取消。排除的载体和只读的 `docker-daemon` 不可选。

TUI 需要 [fzf](https://github.com/junegunn/fzf)；可以用 `PROXYSW_FZF` 指定可执行文件。选择器只接受一个可选动作和 `--proxy`，恢复、强制覆盖和编辑端点仍用命令行或配置文件。TUI 通过 CLI 预览和提交变更（[ADR 0008](docs/adr/0008-tui-is-an-optional-fzf-consumer.md)）。

## 管理范围之外

- 不修改 systemd 用户服务、FlClash 私有配置，或 `all_proxy` / `ALL_PROXY`。
- Docker 的 `off` 只移除两个受管键，不删除配置文件，也不会更新已运行的容器。Compose 服务显式设置的环境变量仍由项目配置决定。容器的 `noProxy` 由项目自行维护，daemon 的代理需另行配置。

## 开发与测试

[`bin/proxysw`](bin/proxysw) 是 Bash 启动器；[`proxy_cli.py`](libexec/proxy_cli.py) 负责解析参数；[`proxy_engine.py`](libexec/proxy_engine.py) 负责快照、冲突检测和写入。新载体在 [`libexec/carriers/`](libexec/carriers/) 导出 `CARRIER` 并加入注册表。开发约定见 [CODING_STANDARDS.md](CODING_STANDARDS.md)，术语和取舍见[术语表](GLOSSARY.md)与 [ADR](docs/adr/)。

本地检查需要 `uvx`（运行 Ruff 和 ShellCheck）、Bats、`jq`、OpenSSH 客户端和当前 Python 环境中的 PyYAML。初次运行 lint 时，`uvx` 可能会下载固定版本的工具。

```bash
./scripts/check          # lint 和全量测试
./scripts/check lint     # 仅 lint
./scripts/check test     # 仅测试
bats tests/niri.bats     # 单个测试文件
```

Bats 用临时 `HOME` 和 XDG 目录，以及 niri、Docker 和 fzf 的桩程序，不修改真实用户配置。真实 fzf 的渲染与键位按[人工冒烟清单](docs/tui-manual-smoke.md)验证。需要本地并行运行测试时，可安装 GNU Parallel 并设置 `PROXYSW_CHECK_JOBS`。

## 许可证

[MIT](LICENSE)
