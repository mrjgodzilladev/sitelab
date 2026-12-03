"""Package versioned sources and fictional screenshots using an explicit allowlist."""

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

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
        )
    output = ROOT / "sitelab-v0.1.0.zip"
    with ZipFile(output, "w", ZIP_DEFLATED) as bundle:
        for path in sorted(selected):
            bundle.write(path, Path("sitelab") / path.relative_to(ROOT))
    with ZipFile(output) as bundle:
        if bundle.testzip() is not None:
            raise RuntimeError("Falha na verificação do ZIP.")
    print(f"{output.name} · {len(selected)} arquivos")


if __name__ == "__main__":
    main()
