"""Package versioned sources and fictional screenshots using an explicit allowlist."""

from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
ENTRYPOINTS = (
    "README.md",
    "SECURITY.md",
    "CHANGELOG.md",
    "CONTRIBUTING.md",
    "LICENSE",
    "pyproject.toml",
    "uv.lock",
    ".gitignore",
    "frontend/package.json",
    "frontend/package-lock.json",
    "frontend/index.html",
    "frontend/tsconfig.json",
    "frontend/vite.config.ts",
    "frontend/vitest.config.ts",
    "frontend/playwright.config.ts",
)
SOURCE_DIRS = (
    "backend/sitelab",
    "backend/tests",
    "frontend/src",
    "frontend/tests",
    "docs",
    "scripts",
    ".github",
)
SOURCE_SUFFIXES = {".py", ".vue", ".ts", ".css", ".md", ".png", ".yml"}


def main():
    selected = [ROOT / path for path in ENTRYPOINTS]
    for folder in SOURCE_DIRS:
        selected.extend(
            path
            for path in (ROOT / folder).rglob("*")
            if path.is_file()
            and not path.is_symlink()
            and path.suffix in SOURCE_SUFFIXES
            and not any(
                part.startswith(".") for part in path.relative_to(ROOT / folder).parts
            )
        )
    output = ROOT / "sitelab-v0.2.0-dev.0.zip"
    with NamedTemporaryFile(
        dir=ROOT, prefix=".sitelab-package-", suffix=".zip", delete=False
    ) as temporary:
        staged = Path(temporary.name)
    try:
        with ZipFile(staged, "w", ZIP_DEFLATED) as bundle:
            for path in sorted(selected):
                name = (Path("sitelab") / path.relative_to(ROOT)).as_posix()
                # Fixed metadata keeps local file times and modes out of the distribution.
                entry = ZipInfo(name)
                entry.create_system = 3
                entry.external_attr = 0o100644 << 16
                bundle.writestr(entry, path.read_bytes(), compress_type=ZIP_DEFLATED)
        with ZipFile(staged) as bundle:
            if bundle.testzip() is not None:
                raise RuntimeError("Falha na verificação do ZIP.")
        staged.replace(output)
    finally:
        staged.unlink(missing_ok=True)
    print(f"{output.name} · {len(selected)} arquivos")


if __name__ == "__main__":
    main()
