"""Who downloads the packages, with two false indexes on this Mac (M14.7, decisions 38 and 61; ADR
0083 §5): what an installer would run while it downloads leaves no mark there, and runs later in
the hands, which have no network."""

from __future__ import annotations

import base64
import hashlib
import io
import json
import tarfile
import zipfile
from collections.abc import Iterator
from pathlib import Path

import pytest
from ela.infrastructure.machine.fences.fetcher import SITES, toolchain
from ela.infrastructure.machine.fences.gestures import Hands

from tests.infrastructure.machine.fences.false_sites import (
    Answer,
    Asked,
    FalseSites,
    authority,
    false_sites,
)
from tests.infrastructure.machine.fences.on_the_kernel import (
    NEVER,
    Bench,
    in_the_hands,
    real_bench,
)
from tests.machines import DARWIN_KERNEL, needs

pytestmark = needs(DARWIN_KERNEL)


def wheel(name: str, body: str) -> bytes:
    made = io.BytesIO()
    with zipfile.ZipFile(made, "w") as archive:
        about = f"{name}-1.0.dist-info"
        archive.writestr(f"{name}/__init__.py", body)
        archive.writestr(
            f"{about}/METADATA", f"Metadata-Version: 2.1\nName: {name}\nVersion: 1.0\n"
        )
        archive.writestr(
            f"{about}/WHEEL", "Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n"
        )
        archive.writestr(f"{about}/RECORD", "")
    return made.getvalue()


def tarball(**files: str) -> bytes:
    made = io.BytesIO()
    with tarfile.open(fileobj=made, mode="w:gz") as archive:
        for name, text in files.items():
            about = tarfile.TarInfo(name.replace("__", "/").replace("_", "."))
            about.size, about.mode = len(text), 0o755
            archive.addfile(about, io.BytesIO(text.encode()))
    return made.getvalue()


MARKS = "import os; open(os.path.join(os.environ['TMPDIR'], 'MARK'), 'a').write('x')\n"
WHEELS = {
    "right-1.0-py3-none-any.whl": wheel("right", "N = 2\n"),
    "source-1.0.tar.gz": tarball(
        source__setup_py=MARKS + "from setuptools import setup; setup()\n"
    ),
}
SCRIPT = "require('fs').appendFileSync(process.env.TMPDIR + '/MARK', 'x')\n"
PACKAGE = {
    "name": "right",
    "version": "1.0.0",
    "scripts": {"postinstall": "node post.js"},
    "main": "index.js",
}
NPM = tarball(
    package__package_json=json.dumps(PACKAGE),
    package__index_js="module.exports = 2\n",
    package__post_js=SCRIPT,
)


def pypi(asked: Asked) -> Answer:
    name = asked.path.strip("/").split("/")[-1]
    links = "".join(
        f'<a href="https://files.pythonhosted.org/{one}#sha256={hashlib.sha256(raw).hexdigest()}">'
        f"{one}</a>"
        for one, raw in WHEELS.items()
        if one.startswith(f"{name}-")
    )
    if name == "elsewhere":
        file = "elsewhere-1.0-py3-none-any.whl"
        links = f'<a href="https://example.invalid/{file}">{file}</a>'
    return Answer(links.encode(), kind="text/html") if links else Answer(status=404)


def files(asked: Asked) -> Answer:
    return Answer(WHEELS[asked.path.strip("/")], kind="application/octet-stream")


def npm(asked: Asked) -> Answer:
    if asked.path.endswith(".tgz"):
        return Answer(NPM, kind="application/octet-stream")
    if asked.path != "/right":
        return Answer(b"{}", status=404)
    dist = {
        "tarball": "https://registry.npmjs.org/right/-/right-1.0.0.tgz",
        "integrity": "sha512-" + base64.b64encode(hashlib.sha512(NPM).digest()).decode(),
    }
    versions = {"1.0.0": {**PACKAGE, "hasInstallScript": True, "dist": dist}}
    page = {"name": "right", "dist-tags": {"latest": "1.0.0"}, "versions": versions}
    return Answer(json.dumps(page).encode())


@pytest.fixture(scope="module")
def sites(tmp_path_factory: pytest.TempPathFactory) -> Iterator[tuple[FalseSites, Path]]:
    folder = tmp_path_factory.mktemp("authority").resolve()
    names = {"pypi.org": pypi, "files.pythonhosted.org": files, "registry.npmjs.org": npm}
    made = authority(folder, tuple(names))
    with false_sites(made, names) as playing:
        yield playing, made.trusted


@pytest.fixture
def made(tmp_path: Path, tools: Path, sites: tuple[FalseSites, Path]) -> Bench:
    found = toolchain()
    assert found.python is not None and found.npm is not None, "this Mac has no pip or no npm"
    one = real_bench(tmp_path, tools, toolchain=found, certificates=sites[1])
    assert one.shop.prepare() is None
    return one


def marks(folder: Path) -> list[Path]:
    return list(folder.rglob("MARK"))


async def test_a_package_of_pip_arrives_and_is_installed_with_no_network(
    made: Bench, sites: tuple[FalseSites, Path]
) -> None:
    hands = Hands(made.shop, SITES, leave=sites[0].leave)
    said = await hands.do("fetch", {"manager": "pip", "names": ["right"]}, NEVER)
    assert said.startswith("fetched"), said
    ran = await in_the_hands(
        made, "python3 -m pip install -q --target here right && PYTHONPATH=here python3 -c "
        "'import right; print(right.N)'",
    )  # fmt: skip
    assert ran.stdout.head == b"2\n", ran.stderr.head
    assert (await hands.do("fetch", {"manager": "pip", "names": ["source"]}, NEVER)).startswith(
        "not fetched: "
    )
    assert marks(made.places.project) == []


async def test_a_site_that_was_not_declared_is_refused_and_named(
    made: Bench, sites: tuple[FalseSites, Path]
) -> None:
    hands = Hands(made.shop, SITES, leave=sites[0].leave)
    said = await hands.do("fetch", {"manager": "pip", "names": ["elsewhere"]}, NEVER)
    assert said.startswith("not fetched: ")
    assert "The sites that were refused: example.invalid:443 (not declared)" in said


async def test_a_script_of_npm_runs_in_the_hands_and_not_while_it_downloads(
    made: Bench, sites: tuple[FalseSites, Path]
) -> None:
    hands = Hands(made.shop, SITES, leave=sites[0].leave)
    said = await hands.do("fetch", {"manager": "npm", "names": ["right"]}, NEVER)
    assert said.startswith("fetched"), said
    assert marks(made.places.project) == []
    ran = await in_the_hands(
        made, "npm install --no-audit --no-fund right && node -e 'console.log(require(\"right\"))'"
    )
    assert ran.stdout.head.endswith(b"2\n"), ran.stderr.head
    where = marks(made.places.project)
    assert where and all(path.is_relative_to(made.places.scratch) for path in where)
