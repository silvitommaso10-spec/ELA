"""Who downloads the packages (M14.7, decision 38; ADR 0083 §5): a name is a name, and what is
downloaded is not run."""

from __future__ import annotations

from pathlib import Path

import pytest

from ela.infrastructure.machine.fences.fetcher import (
    NAMES_MOST,
    SITES,
    Toolchain,
    command,
    refused,
    toolchain,
)

TOOLS = Toolchain(
    python=Path("/t/python3"), node=Path("/t/node"), npm=Path("/t/npm-cli.js"), also=(Path("/t/x"),)
)
NOTHING = Toolchain(python=None, node=None, npm=None)


@pytest.mark.parametrize(
    ("manager", "name"),
    [
        ("pip", "flask"),
        ("pip", "Flask-SQLAlchemy==3.1.1"),
        ("pip", "uvicorn[standard]>=0.30,<1"),
        ("npm", "react"),
        ("npm", "@types/node"),
        ("npm", "next@^15.1.0"),
        ("npm", "@vitejs/plugin-react@4.3.4"),
        ("npm", "typescript@latest"),
    ],
)
def test_the_name_of_a_package_is_fetched(manager: str, name: str) -> None:
    assert refused(manager, [name]) is None


@pytest.mark.parametrize("manager", ["pip", "npm"])
@pytest.mark.parametrize(
    "name",
    [
        "",
        "-r",
        "--index-url=https://evil.example",
        "https://evil.example/x.tgz",
        "git+https://evil.example/x",
        "git+ssh://git@evil.example/x",
        "github:somebody/something",
        "somebody/something",
        "file:../x",
        "../x",
        "./x",
        "/etc/passwd",
        "x @ https://evil.example/x.whl",
        "x; import os",
        "x y",
        "x\n--pre",
        "a@npm:b",
        "x.tgz",
        "x.TGZ",
        "x@y.tgz",
        "x.tar.gz",
        "x-1.0-py3-none-any.whl",
        "x.zip",
        "x" * 121,
    ],
)
def test_an_address_a_path_or_an_option_is_not(manager: str, name: str) -> None:
    why = refused(manager, ["good", name])
    assert why is not None and "is not the name of a package" in why


def test_another_manager_and_a_wrong_number_of_names_are_refused() -> None:
    assert "there is no manager 'cargo'" in str(refused("cargo", ["serde"]))
    assert "between one and" in str(refused("pip", []))
    assert "between one and" in str(refused("pip", ["a"] * (NAMES_MOST + 1)))


def built(manager: str, **changed: Path) -> tuple[list[str], dict[str, str]]:
    made = command(
        manager, ["one", "two"], TOOLS, into=Path("/in"), scratch=Path("/s"), proxy="http://p",
        **changed,
    )  # fmt: skip
    assert made is not None and made.folder == "/s"
    return list(made.argv), dict(made.environment)


def test_pip_takes_only_what_is_already_built_and_reads_no_configuration() -> None:
    argv, environment = built("pip")
    assert argv[:4] == ["/t/python3", "-I", "-m", "pip"]
    assert {"--isolated", "download", "--only-binary=:all:", "--no-cache-dir"} <= set(argv)
    assert argv[-3:] == ["--", "one", "two"]
    assert environment["PIP_CONFIG_FILE"] == "/dev/null"
    assert "--cert" not in argv


def test_npm_runs_no_script_and_reads_no_configuration() -> None:
    argv, environment = built("npm")
    assert argv[:4] == ["/t/node", "/t/npm-cli.js", "install", "--ignore-scripts"]
    assert argv[-3:] == ["--", "one", "two"]
    settings = {environment["npm_config_userconfig"], environment["npm_config_globalconfig"]}
    assert settings == {"/s/no-user-config", "/s/no-global-config"}
    assert "NODE_EXTRA_CA_CERTS" not in environment


def test_the_world_of_who_downloads_is_closed() -> None:
    _, environment = built("npm")
    assert set(environment) == {
        *("PATH", "HOME", "TMPDIR", "LANG", "HTTPS_PROXY", "PIP_CONFIG_FILE"),
        *("npm_config_userconfig", "npm_config_globalconfig"),
    }
    assert environment["HTTPS_PROXY"] == "http://p"


def test_the_certificates_of_a_test_reach_both() -> None:
    argv, _ = built("pip", certificates=Path("/ca.pem"))
    assert argv[argv.index("--cert") + 1] == "/ca.pem"
    _, environment = built("npm", certificates=Path("/ca.pem"))
    assert environment["NODE_EXTRA_CA_CERTS"] == "/ca.pem"


@pytest.mark.parametrize("manager", sorted(SITES))
def test_a_mac_without_the_manager_has_no_command(manager: str) -> None:
    into, scratch = Path("/in"), Path("/s")
    assert command(manager, ["x"], NOTHING, into=into, scratch=scratch, proxy="") is None


def test_the_fence_lets_start_what_was_found_and_nothing_else() -> None:
    assert TOOLS.programs() == (Path("/t/python3"), Path("/t/node"), Path("/t/x"))
    assert NOTHING.programs() == ()


def test_the_programs_are_found_where_they_are_and_not_in_a_path(tmp_path: Path) -> None:
    root = tmp_path.resolve()
    developer, brew = root / "developer", root / "brew"
    framework = developer / "Library/Frameworks/Python3.framework/Versions/3.9"
    keg = brew / "Cellar/node/22"
    real = (
        framework / "bin/python3.9",
        framework / "Resources/Python.app/Contents/MacOS/Python",
        keg / "bin/node",
        keg / "lib/node_modules/npm/bin/npm-cli.js",
        developer / "usr/bin/python3",
        framework / "bin/python3.9-config",
    )
    for path in (*real, brew / "bin/x"):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("", encoding="utf-8")
    (framework / "bin/python3").symlink_to("python3.9")
    (brew / "bin/node").symlink_to(real[2])
    (brew / "bin/npm").symlink_to(real[3])
    found = toolchain(developer, (root / "nothing", brew))
    assert found.programs() == (real[4], real[2], *sorted(real[:2]))
    assert found.npm == real[3]
    nothing = toolchain(root / "nothing", (root / "nothing",))
    assert (nothing.programs(), nothing.npm) == ((), None)
