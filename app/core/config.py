from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import ClassVar

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "development"
    app_name: str = "ClipPilot"
    app_host: str = "0.0.0.0"
    app_port: int = 8100
    api_prefix: str = "/api"
    frontend_origin: str = "http://localhost:5175"

    anthropic_api_key: str = ""
    anthropic_model: str = "claude-opus-4-8"
    # Text LLM (OpenAI-compatible, for ranking/packaging/review)
    llm_api_key: str = ""
    llm_base_url: str = ""
    llm_model: str = ""
    # Vision LLM (OpenAI-compatible, for visual frame analysis)
    llm_vision_api_key: str = ""
    llm_vision_base_url: str = ""
    llm_vision_model: str = ""
    use_mock_llm: bool = True

    use_mock_asr: bool = False
    asr_provider: str = "local_whisper"
    asr_model: str = "base"
    asr_device: str = "cpu"
    asr_compute_type: str = "int8"
    asr_language_hint: str = "zh"
    asr_beam_size: int = 5
    asr_vad_filter: bool = True
    asr_low_confidence_threshold: float = 0.42

    app_workdir: Path = Path(__file__).resolve().parents[1]
    upload_dir: Path = Path(__file__).resolve().parents[1] / "uploads"
    export_dir: Path = Path(__file__).resolve().parents[1] / "exports"
    fixture_dir: Path = Path(__file__).resolve().parents[1] / "data" / "fixtures"
    demo_video_dir: Path = Path(__file__).resolve().parents[1] / "data" / "demo_videos"
    prompt_asset_dir: Path = Path(__file__).resolve().parents[1] / "data" / "prompt_assets"

    model_config: ClassVar[SettingsConfigDict] = SettingsConfigDict(env_file=(".env",), extra="ignore")

    @field_validator("app_workdir", "upload_dir", "export_dir", "fixture_dir", "demo_video_dir", "prompt_asset_dir", mode="before")
    @classmethod
    def _expand_path(cls, value: str | Path) -> Path:
        return Path(value).expanduser().resolve()

    def ensure_runtime_dirs(self) -> None:
        self.upload_dir.mkdir(parents=True, exist_ok=True)
        self.export_dir.mkdir(parents=True, exist_ok=True)
        self.fixture_dir.mkdir(parents=True, exist_ok=True)
        self.demo_video_dir.mkdir(parents=True, exist_ok=True)
        self.prompt_asset_dir.mkdir(parents=True, exist_ok=True)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_runtime_dirs()
    return settings
