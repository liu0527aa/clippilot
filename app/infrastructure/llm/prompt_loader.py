from __future__ import annotations

from pathlib import Path

PROMPT_DIR = Path(__file__).resolve().parents[2] / "agents" / "prompts"


class PromptLoader:
    def __init__(self, prompt_dir: Path | None = None) -> None:
        self.prompt_dir = prompt_dir or PROMPT_DIR

    def load(self, name: str, fallback: str) -> str:
        path = self.prompt_dir / f"{name}.md"
        if path.exists():
            return path.read_text(encoding="utf-8")
        return fallback
