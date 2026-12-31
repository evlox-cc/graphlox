"""GraphLox Product Retrieval Engine (v2.0.0-task-aware).

Strictly isolated from frozen research algorithms (ADCO v1.1, ADCO v1.2.1, Spec 37).
"""

from graphlox.product.context_builder import (
    PatchReadinessContext,
    SourceGroundedBlock,
    SourceGroundedContextBuilder,
)
from graphlox.product.discovery import DISCOVERY_WEIGHTS, DiscoveryMatch, HybridCandidateDiscovery
from graphlox.product.discovery_repo import (
    DiscoveredFile,
    ProjectManifest,
    RepoDiscovery,
    RepoDiscoveryResult,
    is_polyglot_test_path,
)
from graphlox.product.engine import (
    PRODUCT_ENGINE_VERSION,
    DiagnosticCategory,
    RetrievalDiagnostic,
    TaskAwareRetrievalEngine,
    TaskAwareRetrievalResult,
)
from graphlox.product.expansion import ExpandedDependency, TaskAwareDependencyExpander
from graphlox.product.freshness import FreshnessReport, SourceFreshnessManager
from graphlox.product.graph_model import (
    REPO_GRAPH_SCHEMA_VERSION,
    EdgeEvidence,
    EdgeKind,
    EvidenceType,
    GraphEdge,
    GraphNode,
    NodeKind,
    RepoGraph,
    make_node_id,
)
from graphlox.product.literal_index import FilteredLiteralIndex, LiteralHit, classify_literal
from graphlox.product.mcp_server import PRODUCT_MCP_TOOLS, ProductMCPServer
from graphlox.product.parsers import (
    LanguageAdapter,
    LanguageAdapterRegistry,
    build_default_adapter_registry,
)
from graphlox.product.ranking import (
    RANKING_SIGNALS,
    BudgetAllocationResult,
    OmittedCandidate,
    RankedCandidate,
    TaskAwareRanker,
    TokenBudgetManager,
)
from graphlox.product.repo_intel import REPO_INTEL_VERSION, RepoIntelligenceEngine, VerifiedSourceSnippet
from graphlox.product.resolver import CrossFileResolver
from graphlox.product.storage import RepoGraphStore
from graphlox.product.sync import IncrementalSyncEngine, SyncResult
from graphlox.product.task_understanding import (
    OptionalLLMInterpreter,
    TaskConcept,
    TaskIntent,
    TaskSpec,
    TaskUnderstandingEngine,
    split_identifier,
)
from graphlox.product.traversal import (
    TASK_TRAVERSAL_POLICIES,
    AffectedNodeHit,
    affected_nodes,
    get_callees,
    get_callers,
    get_importers,
    get_neighbors,
    get_tests_for_node,
    shortest_path,
)

__all__ = [
    "DISCOVERY_WEIGHTS",
    "PRODUCT_ENGINE_VERSION",
    "PRODUCT_MCP_TOOLS",
    "RANKING_SIGNALS",
    "REPO_GRAPH_SCHEMA_VERSION",
    "REPO_INTEL_VERSION",
    "TASK_TRAVERSAL_POLICIES",
    "AffectedNodeHit",
    "BudgetAllocationResult",
    "CrossFileResolver",
    "DiagnosticCategory",
    "DiscoveredFile",
    "DiscoveryMatch",
    "EdgeEvidence",
    "EdgeKind",
    "EvidenceType",
    "ExpandedDependency",
    "FilteredLiteralIndex",
    "FreshnessReport",
    "GraphEdge",
    "GraphNode",
    "HybridCandidateDiscovery",
    "IncrementalSyncEngine",
    "LanguageAdapter",
    "LanguageAdapterRegistry",
    "LiteralHit",
    "NodeKind",
    "OmittedCandidate",
    "OptionalLLMInterpreter",
    "PatchReadinessContext",
    "ProductMCPServer",
    "ProjectManifest",
    "RankedCandidate",
    "RepoDiscovery",
    "RepoDiscoveryResult",
    "RepoGraph",
    "RepoGraphStore",
    "RepoIntelligenceEngine",
    "RetrievalDiagnostic",
    "SourceFreshnessManager",
    "SourceGroundedBlock",
    "SourceGroundedContextBuilder",
    "SyncResult",
    "TaskAwareDependencyExpander",
    "TaskAwareRanker",
    "TaskAwareRetrievalEngine",
    "TaskAwareRetrievalResult",
    "TaskConcept",
    "TaskIntent",
    "TaskSpec",
    "TaskUnderstandingEngine",
    "TokenBudgetManager",
    "VerifiedSourceSnippet",
    "affected_nodes",
    "build_default_adapter_registry",
    "classify_literal",
    "get_callees",
    "get_callers",
    "get_importers",
    "get_neighbors",
    "get_tests_for_node",
    "is_polyglot_test_path",
    "make_node_id",
    "shortest_path",
    "split_identifier",
]
