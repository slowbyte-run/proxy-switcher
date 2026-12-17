"""niri carrier: the six proxy keys inside ``environment { }``."""

from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import replace

from kdl import (
    environment_block_exists,
    parse_kdl_environment,
    remove_environment_block,
    update_environment,
)
from proxy_common import (
    NODE_FETCH_VALUE,
    NODE_FETCH_VAR,
    PROXY_URL_VARS,
    PROXY_VARS,
    Action,
    proxy_values,
)

from .model import Carrier

NAME = "niri"


def resolve(paths) -> str:
    return os.path.join(paths.config_home, "niri", "config.kdl")


def read_state(path: str) -> str:
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            variables = parse_kdl_environment(handle.read())
    except OSError:
        return "off"
    for key in PROXY_URL_VARS:
        if variables.get(key):
            return "on"
    return "off"


def _values(facts) -> dict[str, str | None]:
    values: dict[str, str | None] = dict(proxy_values(facts.endpoint, facts.no_proxy))
    values[NODE_FETCH_VAR] = NODE_FETCH_VALUE
    return values


def prepare(context, action, text, facts):
    # On the first switch the engine cannot know whether the block was already
    # there; the carrier can, from the text. Later switches read it from the
    # manifest.
    if facts.region_existed is None:
        return replace(facts, region_existed=environment_block_exists(text))
    return facts


def render(action, text, facts):
    if action is Action.ON:
        return update_environment(text, _values(facts))
    if not facts.file_existed:
        return None
    if not facts.region_existed:
        # The block was created by ``on``: remove it again, keeping the rest of
        # the file byte for byte. A file without the block is already off.
        if environment_block_exists(text):
            return remove_environment_block(text)
        return text
    keys = (*PROXY_VARS, NODE_FETCH_VAR)
    return update_environment(text, {key: None for key in keys})


def after_write(context) -> bool:
    """Ask niri to reload; return whether the reload actually happened."""
    binary = shutil.which("niri")
    if not binary:
        context.warn(
            "niri is not available; the configuration will be picked up on the "
            "next niri reload"
        )
        return False

    try:
        completed = subprocess.run(
            [binary, "msg", "action", "load-config-file"],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        context.warn(f"could not ask niri to reload the configuration: {error}")
        return False

    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout or "").strip()
        if detail:
            context.warn(f"niri did not reload the configuration: {detail}")
        else:
            context.warn(
                f"niri did not reload the configuration (exit {completed.returncode})"
            )
        return False
    return True


CARRIER = Carrier(
    name=NAME,
    managed=True,
    tools=("niri-spawned processes", "non-interactive git/curl", "GUI apps"),
    note="",
    resolve=resolve,
    read_state=read_state,
    render=render,
    prepare=prepare,
    after_write=after_write,
)
