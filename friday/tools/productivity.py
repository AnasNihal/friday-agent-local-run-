"""Local notes without a cloud account."""
from datetime import datetime
import os
from pathlib import Path
import tempfile
import uuid
from friday.config import config

MAX_NOTE_CHARS = 12_000


def _notes() -> Path:
    path = Path(config.memory_dir) / "notes"
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    return path


def create_note(text: str) -> str:
    content = text.strip()
    if not content:
        return "I couldn't save an empty note."
    if len(content) > MAX_NOTE_CHARS:
        return f"That note is too long. Keep it under {MAX_NOTE_CHARS} characters."
    directory = _notes()
    filename = directory / f"{datetime.now():%Y%m%d-%H%M%S-%f}-{uuid.uuid4().hex[:8]}.txt"
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            prefix=".note-",
            suffix=".tmp",
            dir=directory,
            delete=False,
        ) as temporary:
            temporary_path = Path(temporary.name)
            temporary.write(content + "\n")
            temporary.flush()
            os.fsync(temporary.fileno())
        os.replace(temporary_path, filename)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
    return f"Note saved locally as {filename.name}."


def read_notes() -> list[str]:
    notes = []
    for item in sorted(_notes().glob("*.txt"))[-20:]:
        try:
            with item.open("r", encoding="utf-8", errors="replace") as stream:
                notes.append(stream.read(MAX_NOTE_CHARS).strip())
        except OSError:
            continue
    return notes


def register(mcp):
    mcp.tool()(create_note)
    mcp.tool()(read_notes)
