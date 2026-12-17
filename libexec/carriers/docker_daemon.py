"""docker-daemon carrier: the daemon's own proxy, shown read-only.

``/etc/docker/daemon.json`` can carry a ``proxies`` block that dockerd uses for
``pull``/``push``. Editing it needs root and a daemon restart, and a restart
stops running containers, so it stays read-only (ADR 0002). The user-level
half -- the proxy environment containers get -- is the ``docker`` carrier.
"""

from __future__ import annotations

from proxy_common import State

from .model import Carrier

NAME = "docker-daemon"


def resolve(paths) -> str:
    return "/etc/docker/daemon.json"


def read_state(path: str) -> str:
    return State.UNMANAGED.value


def render(action, text, facts):
    # Read-only: the carrier is never selected for a switch, so this is only
    # here to satisfy the shared interface.
    return text


CARRIER = Carrier(
    name=NAME,
    managed=False,
    tools=("docker daemon",),
    note="read-only: pull/push need root and a daemon restart",
    resolve=resolve,
    read_state=read_state,
    render=render,
    default_mode=0o644,
)
