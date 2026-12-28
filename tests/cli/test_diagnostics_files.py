"""``ela diagnostics`` prints the block ``files`` (M13.17, ADR 0074; decision 7): the root, the
folders as written and as the disk names them, the folder of the terminal, ELA's places under the
root when there are some, the overlaps when there are some, and the standing waits."""

from __future__ import annotations

from ela.cli.system import _files


def test_the_block_prints_the_places_and_the_overlaps_only_when_there_are_some() -> None:
    bare = {
        "root": "/Users/you",
        "folders": [{"entry": "Documents", "folder": "/Users/you/Documents"}],
        "commands_from": "/Users/you/Documents",
        "inside": [],
        "overlaps": [],
        "waiting": 0,
    }
    full = {
        **bare,
        "inside": [{"what": "ELA's home", "place": "/Users/you/.ela"}],
        "overlaps": ["'Documents/ELA' is inside 'Documents': it opens nothing more"],
        "waiting": 2,
    }

    assert _files(bare) == [
        ("files root", "/Users/you"),
        ("files open", {"Documents": "/Users/you/Documents"}),
        ("commands start from", "/Users/you/Documents"),
        ("disk waits standing", 0),
    ]
    assert _files(full)[3:] == [
        ("never read or written by fs.*", {"ELA's home": "/Users/you/.ela"}),
        ("files overlapping", ["'Documents/ELA' is inside 'Documents': it opens nothing more"]),
        ("disk waits standing", 2),
    ]


def test_an_empty_scope_is_said_and_not_left_blank() -> None:
    """The consistency reading of M13.17, R5: the denial of a program nobody declared points to
    this row, and an empty scope says so."""
    from ela.cli.system import NO_SCOPE, _scopes

    assert _scopes({"fs.write": ["Documents", "Desktop"], "terminal.run": []}) == {
        "fs.write": "Documents, Desktop",
        "terminal.run": NO_SCOPE,
    }


def test_the_boundary_of_a_read_on_a_node_is_said_and_an_empty_one_too() -> None:
    """M13.11 (ADR 0075 §5): one row, the sites a read on a node carries in its order."""
    from ela.cli.system import NO_SCOPE, _node_reads

    assert _node_reads(["a.it", "b.it"]) == ("a read on a node stays within", "a.it, b.it")
    assert _node_reads([]) == ("a read on a node stays within", NO_SCOPE)
