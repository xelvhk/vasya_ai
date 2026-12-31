"""Reject local profile files before distributing a packaged application."""
from pathlib import Path, PurePosixPath
import sys
import zipfile


def forbidden(name: str) -> bool:
    path = PurePosixPath(name.replace(chr(92), "/").lower())
    return (
        path.is_absolute() or ".." in path.parts
        or path.name in {"token.json", "credentials.json", "input.wav", "desktop-model.txt", "approved-setup.json",
                         "avatar_widget.json", "user_profile.json", ".ds_store"}
        or path.name.startswith(".env")
        or path.suffix in {".db", ".sqlite", ".sqlite3", ".p12", ".pfx", ".key"}
    )


def validate(path: Path) -> None:
    if path.is_dir():
        names = [entry.relative_to(path).as_posix() for entry in path.rglob("*")]
    else:
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
    rejected = [name for name in names if forbidden(name)]
    if not names or rejected:
        raise SystemExit(f"Empty or unsafe package: {rejected[:5]}")
    print(f"Checked {len(names)} package entries")


if __name__ == "__main__":
    validate(Path(sys.argv[1]))
