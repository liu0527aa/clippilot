from __future__ import annotations

from pydantic import BaseModel, Field

from app.agents.contracts import TitleCandidate


class NamingRequest(BaseModel):
    file_path: str | None = None
    uploaded_file_ids: list[str] = Field(default_factory=list)
    prompt: str = "为这个视频生成标题"
    count: int = 5

    def validate_input(self) -> None:
        if not self.file_path and not self.uploaded_file_ids:
            raise ValueError("NamingRequest must specify file_path or uploaded_file_ids")


class NamingResult(BaseModel):
    titles: list[TitleCandidate]
    content_source: str  # "transcript" / "visual" / "both"
