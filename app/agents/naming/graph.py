from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from app.agents.naming.contracts import NamingRequest, NamingResult
from app.agents.naming.nodes import intake, name_titles, sample_visual, transcribe
from app.agents.naming.state import NamingState
from app.infrastructure.llm.llm_client import LLMAssistant
from app.services.media.probe import MediaProbeService
from app.services.speech.asr import ASRService
from app.services.storage import UploadResolver

try:
    from langgraph.graph import END, START, StateGraph
except ImportError:
    END = START = None
    StateGraph = None

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class NamingContext:
    resolver: UploadResolver
    probe: MediaProbeService
    asr: ASRService
    llm: LLMAssistant
    export_dir: Path


class NamingWorkflow:
    def __init__(self, context: NamingContext) -> None:
        self.context = context
        self._compiled_graph = self._build_graph() if StateGraph is not None else None

    async def run(self, *, request: NamingRequest) -> NamingResult:
        job_id = f"naming-{uuid4().hex[:8]}"
        initial_state: NamingState = {'job_id': job_id, 'request': request}

        if self._compiled_graph is not None:
            final_state = await self._compiled_graph.ainvoke(initial_state)
        else:
            final_state = await self._run_sequential(initial_state)

        return final_state['naming_result']

    def _build_graph(self):
        graph = StateGraph(NamingState)
        graph.add_node('intake', self._intake)
        graph.add_node('transcribe', self._transcribe)
        graph.add_node('sample_visual', self._sample_visual)
        graph.add_node('name_titles', self._name_titles)

        graph.add_edge(START, 'intake')
        graph.add_edge('intake', 'transcribe')
        graph.add_edge('transcribe', 'sample_visual')
        graph.add_edge('sample_visual', 'name_titles')
        graph.add_edge('name_titles', END)
        return graph.compile()

    async def _run_sequential(self, state: NamingState) -> NamingState:
        for handler in [self._intake, self._transcribe, self._sample_visual, self._name_titles]:
            state.update(await handler(state))
        return state

    async def _intake(self, state: NamingState) -> dict:
        return await intake.run(state, resolver=self.context.resolver, probe=self.context.probe)

    async def _transcribe(self, state: NamingState) -> dict:
        return await transcribe.run(state, asr=self.context.asr)

    async def _sample_visual(self, state: NamingState) -> dict:
        return await sample_visual.run(state, export_dir=self.context.export_dir)

    async def _name_titles(self, state: NamingState) -> dict:
        return await name_titles.run(state, llm=self.context.llm)
