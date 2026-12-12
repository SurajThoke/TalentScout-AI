"""Validated domain contracts. Import specialized types from their owning module."""

from .analysis import BatchAnalysisResult, CompensationAnalysis, DataQualityReport, DemandAnalysis, SkillAnalysis
from .clarification import ClarificationExchange, ClarificationResult, InterruptPayload
from .evidence import (ConfidenceAssessment, EvidenceRecord, VerificationResult,
                       VerificationClaim, VerificationCheck, VerificationIssue)
from .execution import AgentExecutionEvent, ProviderUsage
from .hiring_request import HiringRequest, ResearchReadyRequest
from .job_posting import JobPosting, NormalizedSalary, SalaryRecord
from .market_brief import BriefDraft, MarketBrief
from .search_plan import SearchAttempt, SearchPlan, SearchPlanApproval

__all__ = [
    "AgentExecutionEvent", "BatchAnalysisResult", "BriefDraft", "ClarificationExchange",
    "ClarificationResult", "CompensationAnalysis", "ConfidenceAssessment", "DataQualityReport",
    "DemandAnalysis", "EvidenceRecord", "HiringRequest", "InterruptPayload", "JobPosting",
    "MarketBrief", "NormalizedSalary", "ProviderUsage", "ResearchReadyRequest", "SalaryRecord",
    "SearchAttempt", "SearchPlan", "SearchPlanApproval", "SkillAnalysis", "VerificationResult",
    "VerificationClaim", "VerificationCheck", "VerificationIssue",
]
