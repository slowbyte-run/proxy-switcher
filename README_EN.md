# proxy-switcher

[中文](README.md) | **English**

[![Version](https://img.shields.io/badge/version-0.1.0-orange)](https://github.com/slowbyte-run/proxy-switcher)

`proxysw` switches HTTP/HTTPS proxy settings for [niri](https://github.com/niri-wm/niri) users. The “system proxy” switch in clients such as FlClash may only update GNOME or KDE settings, leaving your shell, npm, and Docker settings untouched. `proxysw` can switch them together or one at a time, and keeps a snapshot of the files as they were before the first switch.

Start your proxy client first. `proxysw` manages configuration files; it does not start or stop the proxy service.

## Installation

You’ll need Linux, Bash, and Python 3.11 or later. Run directly from the checkout; there’s no build step or Python package to install:

```bash
git clone https://github.com/slowbyte-run/proxy-switcher.git
cd proxy-switcher
export PATH="$PWD/bin:$PATH"
proxysw --version
```

The `export` only affects your current shell. If `~/.local/bin` is already on your `PATH`, you can create a symlink from the checkout instead:

```bash
mkdir -p ~/.local/bin
ln -s "$PWD/bin/proxysw" ~/.local/bin/proxysw
```

The launcher follows the symlink back to the checkout. Update the link if you move the repository. The command is named `proxysw` to avoid a collision with `libproxy`’s `proxy` command ([ADR 0005](docs/adr/0005-command-name-is-proxysw.md)).

## First switch

Check the current settings and whether the port is open, then preview the changes. The default endpoint is `http://127.0.0.1:7890`; if your proxy listens elsewhere, update the [configuration](#configuration) first.

```bash
proxysw status --check
proxysw on --dry-run
```

`status` reads the configuration files. `--check` tests whether the endpoint accepts a TCP connection; it does not verify that the proxy can forward requests. `--dry-run` writes nothing.

Once you’ve reviewed the preview, use `proxysw on` to turn on all managed settings. To try the proxy just in your terminal, switch the `shell` carrier and load the settings into your current Bash or Zsh session:

```bash
proxysw on shell && eval "$(proxysw env)"
```

To turn it off and update the current shell:

```bash
proxysw off shell && eval "$(proxysw env)"
```

`on` and `off` update files; they do not change the environment of running processes. `env` generates shell statements from the `shell` carrier’s state and the endpoint for that invocation. If you used `--proxy` to turn it on, pass the same endpoint to `env`. In fish, use `eval (proxysw env --shell fish | string collect)`. The tool does not write to `config.fish` ([ADR 0006](docs/adr/0006-fish-is-not-a-managed-carrier.md)).

## Managed settings

Each configuration location is called a *carrier*. The table shows default paths. niri and pnpm follow `$XDG_CONFIG_HOME`; Docker follows `$DOCKER_CONFIG` when set.

| Carrier | What changes | What it affects |
| --- | --- | --- |
| `niri` | The `environment {}` block in `~/.config/niri/config.kdl` | Processes niri starts after reload, such as GUI apps |
| `shell` | A marked snippet in `~/.bashrc` or `~/.zshrc` | Interactive shells that read the file, and commands they launch, such as `git` and `curl` |
| `npm` | `proxy`, `https-proxy`, and `noproxy` in `~/.npmrc` | npm and Yarn Classic |
| `pnpm` | `httpProxy`, `httpsProxy`, and `noProxy` in `~/.config/pnpm/config.yaml` | pnpm |
| `ssh` | `ProxyCommand` in the `github.com` host block in `~/.ssh/config` | GitHub SSH connections use `ncat` when on and connect directly when off |
| `docker` | `httpProxy` and `httpsProxy` under `proxies.default` in `~/.docker/config.json` | New containers and builds; leaves `noProxy`, `auths`, and per-daemon entries alone |
| `docker-daemon` | `/etc/docker/daemon.json` (read-only) | Daemon proxy settings, used by commands such as `docker pull` and `docker push` |

The interactive shell’s settings override the proxy variables inherited from niri. If `niri` is on and `shell` has been switched off, commands started in that shell won’t get those proxy variables. `$SHELL` selects the rc file: Bash uses `~/.bashrc`; all other values fall back to `~/.zshrc`. Both carriers set `NODE_USE_ENV_PROXY=1` when switched on. Turning `shell` off unsets only the six proxy variables, leaving any Node flag you set yourself alone ([ADR 0004](docs/adr/0004-node-fetch-flag-on-only.md)).

After writing the niri config, `proxysw` tries `niri msg action load-config-file`. If the command fails or `niri` is missing, the file stays updated and `status` reports that it hasn’t been reloaded. If you launch apps through a running DMS launcher, you may need to restart DMS before new apps inherit the updated environment.

## Configuration

The optional settings file is `$XDG_CONFIG_HOME/proxy-switcher/config.toml`, usually `~/.config/proxy-switcher/config.toml`. You can use the defaults without creating the file. Example:

```toml
endpoint = "http://127.0.0.1:7890"
no_proxy = "localhost,127.0.0.1,::1"
# container_endpoint = "http://172.17.0.1:7890"
exclude = ["ssh"]
```

| Key | Default | Purpose |
| --- | --- | --- |
| `endpoint` | `http://127.0.0.1:7890` | Host proxy endpoint; accepts `http://` URLs |
| `no_proxy` | `localhost,127.0.0.1,::1` | Comma-separated proxy exceptions; clients may interpret CIDR differently |
| `container_endpoint` | Unset | Override with an `http://` endpoint reachable from inside containers |
| `exclude` | `[]` | Skip these carriers even if named explicitly on the command line |

Inside a container, `127.0.0.1` points to the container itself. If `container_endpoint` is unset, the `docker` carrier replaces a loopback address with the default bridge gateway. If it cannot find the gateway, it skips the carrier and warns. For rootless Docker or a custom network, set an endpoint the container can actually reach. Even if the gateway is found, make sure the proxy is reachable at that address. See the [Docker carrier design](docs/adr/0009-docker-client-is-a-carrier-with-a-container-endpoint.md).

## Command reference

| Command | Behavior |
| --- | --- |
| `proxysw on [carrier...]` | Turn on the selected carriers; with no names, select all managed carriers |
| `proxysw off [carrier...]` | Turn off proxy settings for the selected carriers |
| `proxysw toggle [carrier...]` | Turn all selected carriers off if they are all `on`; otherwise turn them all on |
| `proxysw restore [carrier...]` | Restore the selected files to their contents before the first switch |
| `proxysw status` | Show carrier states. `--short` shows only the carrier and state columns; `--require-up` probes the port and exits `1` if the probe fails |
| `proxysw env` | Print shell statements. `--shell` accepts `bash`, `zsh`, or `fish`; if omitted, the tool uses `$SHELL` to infer the syntax |
| `proxysw tui [on\|off\|toggle]` | Open the picker; defaults to `toggle` |

`--proxy <url>` supplies an endpoint for one invocation without changing the TOML file. Switch and restore commands accept `--dry-run` to preview, `-v` / `--verbose` to show details, and `--force` to override conflict checks. Run `proxysw --help` for all options.

Non-interactive commands support `--json`. Use `proxysw status --json` to read the state or `proxysw on --dry-run --json` to get a plan. The actual switch returns the same structure, with `dry_run` set to `false`. Each document includes `schema` (currently `2`) for scripts and status bars. `--json` cannot be combined with `--short` or `--verbose`.

Exit codes: `0` for success, `1` for a conflict or execution failure, and `2` for a usage error.

### Turning off and restoring

`off` removes proxy settings according to each carrier’s rules. `restore` writes back the original file byte for byte. If the file already contained proxy settings before the first switch, restoring brings them back. If the file didn’t exist, restoring deletes it. Run `proxysw restore --dry-run` first to see what would change.

The manifest (`manifest.json`) and snapshots (`snapshots/`) live under `$XDG_STATE_HOME/proxy-switcher/`, usually `~/.local/state/proxy-switcher/`. Snapshots hold the full original files. If `proxysw` detects an external edit, it won’t write by default. Use `--force` only after checking what will be overwritten. Docker’s conflict check compares only the two managed keys, but `proxysw restore docker` restores the whole file and may overwrite newer login credentials.

Switch commands take a lock and wait up to five seconds by default. Each file is written atomically on its own. If a multi-carrier switch is interrupted, run `proxysw status` to see what changed. See [off and restore semantics](docs/adr/0003-off-renders-no-proxy-restore-recovers.md) and [switch locking](docs/adr/0007-switch-is-a-locked-transaction.md).

### Interactive picker

Run `proxysw tui` in an interactive terminal, or use `proxysw tui off` to choose the action upfront. Use Tab to select multiple carriers, Ctrl-A to select all, and Enter to review and confirm the changes. Press Esc to cancel. Excluded carriers and the read-only `docker-daemon` cannot be selected.

The picker requires [fzf](https://github.com/junegunn/fzf). Use `PROXYSW_FZF` to point to a specific executable. The picker accepts one optional action and `--proxy`. To restore files, override conflicts, or edit the endpoint, use the CLI or configuration file. The picker calls the CLI to preview and apply changes ([ADR 0008](docs/adr/0008-tui-is-an-optional-fzf-consumer.md)).

## What stays untouched

- systemd user services, FlClash’s private settings, and the `all_proxy` / `ALL_PROXY` variables.
- The Docker client config file itself: `off` removes only the two managed keys and does not update running containers. Compose services keep any environment variables explicitly set by the project. Manage container `noProxy` values in the project and configure the daemon’s proxy separately.

## Development and testing

[`bin/proxysw`](bin/proxysw) is the Bash launcher. [`proxy_cli.py`](libexec/proxy_cli.py) parses arguments, and [`proxy_engine.py`](libexec/proxy_engine.py) handles snapshots, conflict checks, and writes. To add a carrier, export `CARRIER` from a module in [`libexec/carriers/`](libexec/carriers/) and add the module to the registry. See [CODING_STANDARDS.md](CODING_STANDARDS.md) for development conventions, and the [glossary](GLOSSARY.md) and [ADRs](docs/adr/) for terminology and design decisions.

Local checks require `uvx` (to run Ruff and ShellCheck), Bats, `jq`, the OpenSSH client, and PyYAML in your current Python environment. On the first lint run, `uvx` may download the pinned tool versions.

```bash
./scripts/check          # Lint and full test suite
./scripts/check lint     # Lint only
./scripts/check test     # Tests only
bats tests/niri.bats     # One test file
```

Bats uses temporary `HOME` and XDG directories and stubs for niri, Docker, and fzf. It does not modify your real user configuration. Use the [manual smoke checklist](docs/tui-manual-smoke.md) to verify rendering and key bindings with real fzf. To run tests in parallel locally, install GNU Parallel and set `PROXYSW_CHECK_JOBS`.

## License

[MIT](LICENSE)
