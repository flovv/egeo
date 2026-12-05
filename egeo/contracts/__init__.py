"""Public data contracts for egeo."""

from egeo.contracts.models import (
    CandidateSet,
    ConstraintQuery,
    ConsumerPersona,
    DatasetBundle,
    ProductListing,
    SpecValue,
    SpecVariant,
)
from egeo.contracts.results import (
    AgentReadinessReport,
    EngineMetrics,
    EvaluationReport,
    FactualityAudit,
    FactualityClaim,
    OptimizationIteration,
    OptimizationTrace,
    PersonaVariantCell,
    PretestMatrixReport,
    QueryComparison,
    ReadinessCheck,
    SingleRerankResult,
)

__all__ = [
    "AgentReadinessReport",
    "CandidateSet",
    "ConstraintQuery",
    "ConsumerPersona",
    "DatasetBundle",
    "EngineMetrics",
    "EvaluationReport",
    "FactualityAudit",
    "FactualityClaim",
    "OptimizationIteration",
    "OptimizationTrace",
    "PersonaVariantCell",
    "PretestMatrixReport",
    "ProductListing",
    "QueryComparison",
    "ReadinessCheck",
    "SingleRerankResult",
    "SpecValue",
    "SpecVariant",
]
