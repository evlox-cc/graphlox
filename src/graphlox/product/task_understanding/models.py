"""Data models for the GraphLox Product Task Understanding Layer (v2.0.0-task-aware)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Protocol


class TaskIntent(StrEnum):
    """High-level developer intent inferred from a natural-language request."""

    IMPLEMENT_FEATURE = "implement_feature"
    BUG_FIX = "bug_fix"
    REFACTOR = "refactor"
    ADD_TESTS = "add_tests"
    CODE_UNDERSTANDING = "code_understanding"
    MIGRATION = "migration"
    INTEGRATION = "integration"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class TaskConcept:
    """One structured concept extracted or inferred from a task request."""

    name: str
    origin: str  # "explicit" | "inferred" | "repo_grounded"
    confidence: float
    evidence: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "origin": self.origin,
            "confidence": round(self.confidence, 4),
            "evidence": self.evidence,
        }


@dataclass(frozen=True, slots=True)
class TaskSpec:
    """Structured retrieval specification derived from a developer request."""

    task_description: str
    intent: TaskIntent
    explicit_requirements: tuple[str, ...]
    entities: tuple[str, ...]
    actions: tuple[str, ...]
    technical_concepts: tuple[TaskConcept, ...]
    search_terms: tuple[str, ...]
    symbol_candidates: tuple[str, ...]
    file_candidates: tuple[str, ...]
    dependency_hints: tuple[str, ...]
    exclusions: tuple[str, ...]
    confidence: float
    unresolved_ambiguity: tuple[str, ...]
    unknown_information: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_description": self.task_description,
            "intent": self.intent.value,
            "explicit_requirements": list(self.explicit_requirements),
            "entities": list(self.entities),
            "actions": list(self.actions),
            "technical_concepts": [c.to_dict() for c in self.technical_concepts],
            "search_terms": list(self.search_terms),
            "symbol_candidates": list(self.symbol_candidates),
            "file_candidates": list(self.file_candidates),
            "dependency_hints": list(self.dependency_hints),
            "exclusions": list(self.exclusions),
            "confidence": round(self.confidence, 4),
            "unresolved_ambiguity": list(self.unresolved_ambiguity),
            "unknown_information": list(self.unknown_information),
        }


class OptionalLLMInterpreter(Protocol):
    """Optional opt-in adapter for LLM-assisted task refinement.

    Never invoked unless explicitly supplied AND ``allow_external_transmission=True``.
    """

    def refine(self, task_description: str, base_spec: TaskSpec) -> TaskSpec: ...
