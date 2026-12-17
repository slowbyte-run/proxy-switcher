"""The small interface every proxy carrier implements.

A carrier describes one place that holds proxy settings. It resolves its path,
reads its current switch state, renders the file contents for ``on`` and
``off``, and may run a hook after a successful write or provide carrier-specific
facts before rendering. The shared engine in ``proxy_engine.py`` owns snapshots,
conflict detection, atomic writes and the manifest; carriers know nothing about
those.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from proxy_common import Action


class CarrierError(Exception):
    """A carrier cannot read or render its file.

    Reported as a per-carrier failure (exit 1) rather than a crash: a broken
    ``~/.docker/config.json`` must not take the whole switch down with a
    traceback, and the other carriers still need their chance to run.
    """


class CarrierWarning(Exception):
    """The carrier cannot act right now, but the switch should still succeed.

    Docker raises it when the daemon is unreachable and the container-side
    address cannot be derived. The file is left alone and the message travels
    in the plan's ``warning`` field, so ``--json`` and the TUI see it too.
    """


@dataclass(frozen=True)
class Paths:
    """The two directories a carrier resolves its file from.

    One shape for both the switch engine and the read-only status view, so
    ``resolve`` has an explicit interface instead of duck-typing two contexts.
    """

    home: str
    config_home: str


@dataclass(frozen=True)
class RenderFacts:
    """What a carrier needs to know to render on/off beyond the current text.

    ``file_existed`` and ``region_existed`` describe the carrier before its
    first switch: whether the file existed, and whether the managed region
    already existed inside it. ``region_existed`` is ``None`` until ``prepare``
    fills it from the text (or the engine falls back to ``file_existed``).
    """

    endpoint: str
    no_proxy: str
    container_endpoint: str = ""
    file_existed: bool = True
    region_existed: bool | None = None


@dataclass(frozen=True)
class Carrier:
    name: str
    managed: bool
    tools: tuple[str, ...]
    note: str
    resolve: Callable[[Paths], str]
    read_state: Callable[[str], str]
    # One entry for both actions: ``None`` means the file should not exist.
    # Owns the carrier's off semantics (delete the file, remove the managed
    # region, drop keys, or render the canonical no-proxy state).
    render: Callable[[Action, str, RenderFacts], str | None]
    # Optional: adjust the facts before rendering when the carrier needs
    # something the engine cannot know (docker derives the container endpoint
    # from the daemon; niri/ssh/npm/pnpm record whether their region existed).
    prepare: Callable[[Any, Action, str, RenderFacts], RenderFacts] | None = None
    after_write: Callable[[Any], bool] | None = None
    # Shown instead of ``note`` while the carrier is off (for consequences that
    # only apply to the off state, such as ssh direct access being unreachable).
    note_off: str = ""
    default_mode: int = 0o644
    # Rendered content can depend on something outside the file -- ssh shells
    # out to ``ncat``. Called with the text the carrier is about to write (or,
    # for ``status``, the text already on disk) and returns a warning, which the
    # engine prints before writing and ``status`` appends to the note.
    check_rendered: Callable[[str | None], str] | None = None
    # Conflict detection hashes the whole file by default. A carrier whose file
    # another tool rewrites in full (docker rewrites config.json on login, token
    # refresh and context switches) can fingerprint only the region it owns, so
    # unrelated edits do not look like a conflict. The engine compares and
    # stores this value in place of the file hash; ``restore`` still replays the
    # whole-file snapshot.
    managed_fingerprint: Callable[[str | None], str | None] | None = None
