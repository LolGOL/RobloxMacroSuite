"""Stage a Windows OneFile release and its LGPL §4(d)(0) materials."""
import hashlib
import platform
import subprocess
import sys
from difflib import unified_diff
from importlib.metadata import version
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZIP_DEFLATED, ZipFile

from PyInstaller.archive.readers import CArchiveReader

from core.version import APP_VERSION

OUT = Path("dist") / f"v{APP_VERSION}"
CACHE = Path("build/audit")
QT = "6.12.0"


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def sources() -> list[Path]:
    hashes = {name: sha for sha, name in (
        line.split() for line in Path("licenses/SOURCE-SHA256.txt").read_text().splitlines()
    )}
    urls = {
        f"{module}-{QT}.tar.gz": f"https://codeload.github.com/qt/{module}/tar.gz/refs/tags/v{QT}"
        for module in ("qtbase", "qtimageformats", "qtsvg", "qttranslations")
    }
    urls[f"pyside-{QT}.tar.gz"] = (
        f"https://codeload.github.com/qtproject/pyside-pyside-setup/tar.gz/refs/tags/v{QT}"
    )
    urls["pynput.tar.gz"] = "https://codeload.github.com/moses-palmer/pynput/tar.gz/refs/tags/v1.8.2"
    CACHE.mkdir(parents=True, exist_ok=True)
    for name, url in urls.items():
        path = CACHE / name
        if not path.exists():
            with urlopen(url, timeout=120) as response:
                data = response.read()
            if hashlib.sha256(data).hexdigest() != hashes[name]:
                raise ValueError(name)
            path.write_bytes(data)
        if digest(path) != hashes[name]:
            raise ValueError(name)
    return [CACHE / name for name in urls]


def package(archives: list[Path]) -> None:
    exe = OUT / "RobloxMacroSuite.exe"
    reader = CArchiveReader(str(exe))
    files = [Path("THIRD_PARTY_NOTICES.txt"), *sorted(Path("licenses").rglob("*"))]
    files = [p for p in files if p.is_file()]
    expected = Path("docs/release-notices.txt").read_text(encoding="utf8").splitlines()
    if sorted(p.as_posix() for p in files) != expected:
        raise ValueError("Review changes to the required notice list")
    for path in files:
        if not path.stat().st_size or reader.extract(str(path)) != path.read_bytes():
            raise ValueError(path)
    manifest = reader.extract(r"licenses\BUILD-VERSIONS.txt")
    binaries = []
    for name in sorted(reader.toc):
        if Path(name).suffix.lower() == ".dll" and Path(name).name.lower().startswith(
            ("msvcp140", "vcruntime140", "concrt140", "ucrtbase", "api-ms-win-")
        ):
            raise ValueError(f"System runtime must not ship in OneFile: {name}")
        if name.startswith("assets\\") and reader.extract(name) != Path(name).read_bytes():
            raise ValueError(name)
        if name.lower().endswith((".dll", ".pyd", ".qm")):
            binaries.append(f"{hashlib.sha256(reader.extract(name)).hexdigest()}  {name}")
    inventory = "\n".join(binaries) + "\n"
    (OUT / "BINARIES.txt").write_text(inventory, encoding="utf8")
    (OUT / "BUILD-VERSIONS.txt").write_bytes(manifest)
    expected_inventory = Path("docs/release-binaries.txt").read_text(encoding="utf8")
    if inventory != expected_inventory:
        print(
            "\n".join(unified_diff(
                expected_inventory.splitlines(), inventory.splitlines(),
                fromfile="expected binary inventory", tofile="actual binary inventory",
                lineterm="",
            )),
            flush=True,
        )
        raise ValueError("Binary inventory changed. Review sources and notices before release.")
    files.extend(map(Path, ("main.py", "RobloxMacroSuite.spec", "requirements.txt")))
    for folder in ("backend", "core", "ui"):
        files.extend(sorted(Path(folder).rglob("*.py")))
    files.extend(Path(name) for name in sorted(reader.toc) if name.startswith("assets\\"))
    kit = OUT / f"RobloxMacroSuite-v{APP_VERSION}-relink.zip"
    with ZipFile(kit, "w", ZIP_DEFLATED) as z:
        for path in files:
            z.write(path)
        z.writestr("BUILD-VERSIONS.txt", manifest)
        z.writestr("BINARIES.txt", inventory)
        z.writestr("SOURCE-HASHES.txt", "".join(f"{digest(p)}  sources/{p.name}\n" for p in archives))
        for path in archives:
            z.write(path, "sources/" + path.name, compress_type=0)
    for path in (exe, kit):
        Path(str(path) + ".sha256").write_text(f"{digest(path)}  {path.name}\n", encoding="ascii")


def main() -> None:
    if platform.python_version() != "3.14.6" or platform.machine() != "AMD64":
        raise RuntimeError("Use CPython 3.14.6 x64")
    for line in Path("requirements.txt").read_text().splitlines():
        name, expected = line.split()[0].split("==")
        if version(name) != expected:
            raise ValueError(name)
    if version("PySide6-Essentials") != QT or version("pynput") != "1.8.2":
        raise ValueError("Update source archives")
    archives = sources()
    subprocess.run(
        [
            sys.executable, "-m", "PyInstaller", "--clean", "--noconfirm",
            "--distpath", str(OUT), "RobloxMacroSuite.spec",
        ],
        check=True,
    )
    package(archives)


if __name__ == "__main__":
    main()
