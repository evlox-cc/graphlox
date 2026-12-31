"""Single authoritative ADCO v1.2.1 objective evaluator shared by greedy and MILP.

Implements Spec 28:
- §16.1: Authoritative global objective ``F_1_2(S)``, exact marginal gain
  ``Delta F_1_2(B | S) = F_1_2(S oplus B) - F_1_2(S) >= 0``, zero utility/match for
  dependency-only nodes ``C_ext \\ C``.
- §13.3: 3-part mandatory dependency completeness metrics
  (``tier2_complete_ratio``, ``tier1_degraded_count``, ``omitted_count``,
  ``dependency_tier2_complete``).
"""

from __future__ import annotations

from collections.abc import Mapping

from graphlox.adco_v121.intelligence import ADCOv121IntelligenceResult
from graphlox.adco_v121.models import ADCOv121Config, DependencyCompletenessMetrics
from graphlox.models import ContextTier


class ADCOv121ObjectiveEvaluator:
    """Authoritative evaluator for ``F_1_2(S)`` shared identically by greedy and MILP."""

    def __init__(
        self,
        intel: ADCOv121IntelligenceResult,
        config: ADCOv121Config | None = None,
    ) -> None:
        self._intel = intel
        self._config = config or ADCOv121Config()
        self._task_kind = intel.base_intelligence.task_kind
        self._eta = self._config.eta_for_task(self._task_kind)
        self._c_set = frozenset(intel.candidate_ids_c)
        self._candidates = {c.symbol_id: c for c in intel.base_intelligence.candidates}
        self._features = {f.symbol_id: f for f in intel.base_intelligence.features}
        self._requirements = intel.base_intelligence.requirement_set

        # Precompute matchable requirements & total matchable weight.
        self._matchable = self._requirements.matchable_requirements
        self._matchable_weight_sum = sum(r.weight for r in self._matchable)
        self._total_weight_sum = sum(r.weight for r in self._requirements.requirements)
        self._matchable_weights: dict[str, float] = {r.req_id: r.weight for r in self._matchable}

        # Map symbol_id -> {req_id: score} STRICTLY for candidates in C (zero for C_ext \ C).
        self._sym_req_scores: dict[str, dict[str, float]] = {}
        self._sym_matchable_pairs: dict[str, tuple[tuple[str, float, float], ...]] = {}
        for sid, feat in self._features.items():
            if sid in self._c_set:
                rmap = dict(feat.requirement_matches)
                self._sym_req_scores[sid] = rmap
                mpairs = tuple(
                    (rid, sc, self._matchable_weights[rid])
                    for rid, sc in rmap.items()
                    if sc > 0.0 and rid in self._matchable_weights
                )
                if mpairs:
                    self._sym_matchable_pairs[sid] = mpairs

    @property
    def config(self) -> ADCOv121Config:
        return self._config

    @property
    def eta_tuple(self) -> tuple[float, float, float, float]:
        return self._eta

    def eta(self, tier: ContextTier) -> float:
        return self._eta[int(tier)]

    def match_score(self, symbol_id: str, req_id: str) -> float:
        """Return ``match(v, r)`` (0.0 for dependency-only nodes in ``C_ext \\ C``)."""
        if symbol_id not in self._c_set:
            return 0.0
        return self._sym_req_scores.get(symbol_id, {}).get(req_id, 0.0)

    def node_utility(self, symbol_id: str, tier: ContextTier) -> float:
        """Compute ``u_1_2(v, ell)`` (Spec 28 §16.1; 0.0 for ``ell=0`` or ``v not in C``)."""
        if tier == ContextTier.EXCLUDED or symbol_id not in self._c_set:
            return 0.0
        cand = self._candidates.get(symbol_id)
        if cand is None:
            return 0.0
        base = (
            self._config.w_rel * cand.relevance_score + self._config.w_dep * cand.dependency_score
        )
        return self.eta(tier) * cand.confidence_score * cand.freshness_score * base

    def matchable_coverage(self, state: Mapping[str, ContextTier]) -> float:
        """Compute weighted max-coverage ``Cov_match(S, R_1_2)`` in ``[0.0, 1.0]``."""
        if not self._matchable or self._matchable_weight_sum <= 0.0:
            return 0.0
        covered_sum = 0.0
        for req in self._matchable:
            best = 0.0
            for sid, tier in state.items():
                if tier == ContextTier.EXCLUDED or sid not in self._c_set:
                    continue
                m = self._sym_req_scores.get(sid, {}).get(req.req_id, 0.0)
                if m > 0.0:
                    val = self.eta(tier) * m
                    if val > best:
                        best = val
            covered_sum += req.weight * best
        return covered_sum / self._matchable_weight_sum

    def total_coverage(self, state: Mapping[str, ContextTier]) -> float:
        """Compute ``Cov_total(S, R_1_2)`` over all matchable + explicit + keyword requirements."""
        if not self._requirements.requirements or self._total_weight_sum <= 0.0:
            return 0.0
        covered_sum = 0.0
        for req in self._requirements.requirements:
            best = 0.0
            for sid, tier in state.items():
                if tier == ContextTier.EXCLUDED or sid not in self._c_set:
                    continue
                m = self._sym_req_scores.get(sid, {}).get(req.req_id, 0.0)
                if m > 0.0:
                    val = self.eta(tier) * m
                    if val > best:
                        best = val
            covered_sum += req.weight * best
        return covered_sum / self._total_weight_sum

    def evaluate(self, state: Mapping[str, ContextTier]) -> float:
        """Evaluate authoritative global objective ``F_1_2(S)`` (Spec 28 §16.1)."""
        node_sum = sum(
            self.node_utility(sid, tier)
            for sid, tier in state.items()
            if tier > ContextTier.EXCLUDED
        )
        return node_sum + self._config.w_cov * self.matchable_coverage(state)

    def marginal_gain(
        self,
        state: Mapping[str, ContextTier],
        bundle: Mapping[str, ContextTier],
    ) -> float:
        """Exact marginal gain ``Delta F_1_2(B | S) = F_1_2(S oplus B) - F_1_2(S)``."""
        merged: dict[str, ContextTier] = dict(state)
        changed = False
        for sid, tier in bundle.items():
            cur = merged.get(sid, ContextTier.EXCLUDED)
            if tier > cur:
                merged[sid] = tier
                changed = True
        if not changed:
            return 0.0
        return self.evaluate(merged) - self.evaluate(state)

    def build_incremental_coverage(self, state: Mapping[str, ContextTier]) -> dict[str, float]:
        """Initialize per-requirement max coverage vector ``best[req_id]`` for *state*."""
        best: dict[str, float] = {r.req_id: 0.0 for r in self._matchable}
        if not best:
            return best
        for sid, tier in state.items():
            if tier == ContextTier.EXCLUDED:
                continue
            mpairs = self._sym_matchable_pairs.get(sid)
            if not mpairs:
                continue
            eta_t = self._eta[int(tier)]
            for rid, sc, _ in mpairs:
                val = eta_t * sc
                if val > best[rid]:
                    best[rid] = val
        return best

    def matchable_coverage_from_best(self, req_best: Mapping[str, float]) -> float:
        """Compute exact ``Cov_match(S, R_1_2)`` from incremental ``req_best``."""
        if not self._matchable or self._matchable_weight_sum <= 0.0:
            return 0.0
        covered_sum = sum(r.weight * req_best.get(r.req_id, 0.0) for r in self._matchable)
        return covered_sum / self._matchable_weight_sum

    def marginal_gain_incremental(
        self,
        state: Mapping[str, ContextTier],
        req_best: Mapping[str, float],
        bundle: Mapping[str, ContextTier],
    ) -> float:
        """O(|bundle|) exact marginal gain mathematically equivalent to ``marginal_gain``."""
        delta_node = 0.0
        touched: dict[str, float] = {}
        changed = False

        for sid, new_tier in bundle.items():
            old_tier = state.get(sid, ContextTier.EXCLUDED)
            if new_tier <= old_tier:
                continue
            changed = True
            if sid not in self._c_set:
                continue
            delta_node += self.node_utility(sid, new_tier) - self.node_utility(sid, old_tier)
            mpairs = self._sym_matchable_pairs.get(sid)
            if mpairs:
                eta_new = self._eta[int(new_tier)]
                for rid, sc, _ in mpairs:
                    val = eta_new * sc
                    prev_best = touched.get(rid, req_best.get(rid, 0.0))
                    if val > prev_best:
                        touched[rid] = val

        if not changed:
            return 0.0
        if not touched or self._matchable_weight_sum <= 0.0:
            return delta_node

        delta_cov_num = 0.0
        for rid, new_best in touched.items():
            old_best = req_best.get(rid, 0.0)
            if new_best > old_best:
                delta_cov_num += self._matchable_weights[rid] * (new_best - old_best)
        return delta_node + self._config.w_cov * (delta_cov_num / self._matchable_weight_sum)

    def update_incremental_coverage(
        self,
        req_best: dict[str, float],
        bundle: Mapping[str, ContextTier],
    ) -> None:
        """Update ``req_best`` in-place after accepting *bundle*."""
        if not req_best:
            return
        for sid, new_tier in bundle.items():
            if new_tier == ContextTier.EXCLUDED:
                continue
            mpairs = self._sym_matchable_pairs.get(sid)
            if not mpairs:
                continue
            eta_new = self._eta[int(new_tier)]
            for rid, sc, _ in mpairs:
                val = eta_new * sc
                if val > req_best[rid]:
                    req_best[rid] = val


def compute_completeness_metrics(
    state: Mapping[str, ContextTier],
    mandatory_deps_map: Mapping[str, tuple[str, ...]],
) -> DependencyCompletenessMetrics:
    """Compute exact 3-part mandatory dependency completeness metrics (Spec 28 §13.3)."""
    total_pairs = 0
    t2_sat = 0
    t1_deg = 0
    omitted = 0

    for sid, tier in sorted(state.items()):
        if tier != ContextTier.TIER_3_FULL_CODE:
            continue
        for dep_id in mandatory_deps_map.get(sid, ()):
            total_pairs += 1
            dep_tier = state.get(dep_id, ContextTier.EXCLUDED)
            if dep_tier >= ContextTier.TIER_2_SIGNATURE:
                t2_sat += 1
            elif dep_tier == ContextTier.TIER_1_SUMMARY:
                t1_deg += 1
            else:
                omitted += 1

    ratio = (t2_sat / total_pairs) if total_pairs > 0 else 1.0
    complete = (t1_deg == 0) and (omitted == 0)
    return DependencyCompletenessMetrics(
        tier2_complete_ratio=ratio,
        tier1_degraded_count=t1_deg,
        omitted_count=omitted,
        dependency_tier2_complete=complete,
        total_mandatory_pairs=total_pairs,
        tier2_satisfied_pairs=t2_sat,
    )
