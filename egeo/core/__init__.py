"""Core E-GEO engine exports."""

from egeo.core.evaluator import evaluate_async, evaluate_candidate_sets_async
from egeo.core.fact_guard import audit_factuality_async, run_deterministic_guard
from egeo.core.metrics import build_evaluation_report, paired_bootstrap_ci, wilcoxon_p_value
from egeo.core.optimizer import optimize_async
from egeo.core.pretest import pretest_matrix_async
from egeo.core.prompts import UNIVERSAL_GEO_PLAYBOOK_PROMPT
from egeo.core.query_gen import generate_constraint_queries_async
from egeo.core.readiness import audit_agent_readiness, build_schema_org_jsonld

__all__ = [
    "UNIVERSAL_GEO_PLAYBOOK_PROMPT",
    "audit_agent_readiness",
    "audit_factuality_async",
    "build_evaluation_report",
    "build_schema_org_jsonld",
    "evaluate_async",
    "evaluate_candidate_sets_async",
    "generate_constraint_queries_async",
    "optimize_async",
    "paired_bootstrap_ci",
    "pretest_matrix_async",
    "run_deterministic_guard",
    "wilcoxon_p_value",
]
