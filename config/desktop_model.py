"""Explicit, reversible desktop choice without rewriting the user's .env."""
from pathlib import Path
from tempfile import NamedTemporaryFile

MODELS = ("qwen2.5:1.5b", "qwen2.5:3b", "llama3")
FILE = "desktop-model.txt"


def load_choice(directory: Path) -> str | None:
    try:
        model = (directory / FILE).read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError):
        return None
    return model if model in MODELS else None


def choose_model(directory: Path, model: str | None) -> None:
    target = directory / FILE
    if model is None:
        target.unlink(missing_ok=True)
        return
    if model not in MODELS:
        raise ValueError("Unsupported model")
    with NamedTemporaryFile(mode="w", dir=directory, delete=False, encoding="utf-8") as file:
        file.write(model)
    Path(file.name).replace(target)
