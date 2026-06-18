from __future__ import annotations

import json
from pathlib import Path

from app.agents.contracts import ExportArtifact, FinalClipPackage, PackagingSuggestion, RoughCutPlan, SubtitleAsset


class ExportPackagerService:
    def __init__(self, export_dir: Path) -> None:
        self.export_dir = export_dir

    def package(
        self,
        *,
        job_id: str,
        summary: str,
        selected_clips,
        rough_cut_plans: list[RoughCutPlan],
        subtitles: list[SubtitleAsset],
        packaging: list[PackagingSuggestion],
        prior_artifacts: list[ExportArtifact],
    ) -> FinalClipPackage:
        run_dir = self.export_dir / job_id
        manifest_path = run_dir / 'export_manifest.json'
        manifest_payload = {
            'summary': summary,
            'rough_cut_plans': [item.model_dump(mode='json') for item in rough_cut_plans],
            'subtitles': [item.model_dump(mode='json') for item in subtitles],
            'packaging': [item.model_dump(mode='json') for item in packaging],
        }
        manifest_path.write_text(json.dumps(manifest_payload, ensure_ascii=False, indent=2), encoding='utf-8')
        artifacts = list(prior_artifacts)
        artifacts.append(
            ExportArtifact(
                name=manifest_path.name,
                kind='manifest',
                path=str(manifest_path),
                download_path=f"/api/exports/{job_id}/download/{manifest_path.name}",
            )
        )
        return FinalClipPackage(
            summary=summary,
            selected_clips=list(selected_clips),
            rough_cut_plans=rough_cut_plans,
            subtitles=subtitles,
            packaging=packaging,
            artifacts=artifacts,
        )
