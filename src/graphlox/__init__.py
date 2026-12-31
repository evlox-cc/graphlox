"""GraphLox: An Agent-Agnostic Knowledge Graph Framework for Context Optimization.

Public top-level exports providing stable access to the high-level Python API,
core canonical models, ADCO v1.1 optimization, UDD-1 two-zone context assembly,
and agent-agnostic delivery contracts.
"""

_ADCO_V121_EXPORTS = frozenset(
    {
        "ADCOv121Assembler",
        "ADCOv121Config",
        "ADCOv121Optimizer",
        "ADCOv121Result",
        "AlgorithmVersion",
        "SolverRegime",
    }
)


def __getattr__(name: str) -> object:
    if name in _ADCO_V121_EXPORTS:
        import importlib

        mod = importlib.import_module("graphlox.adco_v121")
        val = getattr(mod, name)
        globals()[name] = val
        return val
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
from graphlox.api import (
    FileSystemSourceHashProvider,
    GraphLoxConfig,
    GraphLoxContextBundle,
    GraphLoxError,
    GraphLoxWorkspace,
)
from graphlox.assembly import (
    AssembledContext,
    AssemblyConfig,
    AssemblyMode,
    ContextAssembler,
    FreshnessStatus,
    SessionAssemblyState,
)
from graphlox.integrations import (
    AgentContextBridge,
    ContextDeliveryEnvelope,
    DeliveryAcknowledgment,
    DeliveryReceipt,
    DeliveryStatus,
)
from graphlox.intelligence import TaskKind
from graphlox.interfaces import (
    ContextAssemblerInterface,
    GraphInterface,
    OptimizerInterface,
    ParserInterface,
    PersistenceInterface,
    SourceHashProvider,
    TokenizerInterface,
)
from graphlox.models import (
    SCHEMA_VERSION,
    Candidate,
    CodeGraph,
    ConfidenceLevel,
    ContextSelection,
    ContextTier,
    GraphStats,
    IndexStatus,
    OmittedDependency,
    Relationship,
    RelationshipType,
    Repository,
    ResolutionStatus,
    SelectedCandidate,
    SelectionStatus,
    SourceFile,
    Symbol,
    SymbolSpan,
    SymbolType,
    Tier1Summary,
    Tier2Signature,
    Tier3FullCode,
)
from graphlox.optimization import ADCOConfig, ADCOOptimizer

__version__ = "0.2.0"

__all__ = [
    "SCHEMA_VERSION",
    "ADCOConfig",
    "ADCOOptimizer",
    "ADCOv121Assembler",
    "ADCOv121Config",
    "ADCOv121Optimizer",
    "ADCOv121Result",
    "AlgorithmVersion",
    "AgentContextBridge",
    "AssembledContext",
    "AssemblyConfig",
    "AssemblyMode",
    "Candidate",
    "CodeGraph",
    "ConfidenceLevel",
    "ContextAssembler",
    "ContextAssemblerInterface",
    "ContextDeliveryEnvelope",
    "ContextSelection",
    "ContextTier",
    "DeliveryAcknowledgment",
    "DeliveryReceipt",
    "DeliveryStatus",
    "FileSystemSourceHashProvider",
    "FreshnessStatus",
    "GraphInterface",
    "GraphLoxConfig",
    "GraphLoxContextBundle",
    "GraphLoxError",
    "GraphLoxWorkspace",
    "GraphStats",
    "IndexStatus",
    "OmittedDependency",
    "OptimizerInterface",
    "ParserInterface",
    "PersistenceInterface",
    "Relationship",
    "RelationshipType",
    "Repository",
    "ResolutionStatus",
    "SelectedCandidate",
    "SelectionStatus",
    "SessionAssemblyState",
    "SolverRegime",
    "SourceFile",
    "SourceHashProvider",
    "Symbol",
    "SymbolSpan",
    "SymbolType",
    "TaskKind",
    "Tier1Summary",
    "Tier2Signature",
    "Tier3FullCode",
    "TokenizerInterface",
    "__version__",
]
