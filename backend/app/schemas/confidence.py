from typing import Literal

from pydantic import model_validator

from .common import IDs, ConfidenceLevel, Count, DomainModel, HiringOutlook, Text
from .evidence import ConfidenceAssessment


class Outlook(DomainModel):
    level: HiringOutlook
    reason: Text
    confidence: ConfidenceLevel
    limitations: list[Text]


class QualifiedOutlook(Outlook):
    policy_version: Text
    evidence_ids: IDs
    observed_indicators: dict[Text, Count]
    missing_indicators: IDs
    rules: IDs
    provisional: bool


class Limitation(DomainModel):
    limitation_id: Text
    category: Text
    severity: Literal["major", "note"]
    dimensions: IDs
    description: Text
    counts: dict[Text, Count]
    evidence_ids: IDs


class ConfidenceSummary(DomainModel):
    policy_version: Text
    assessments: dict[Text, ConfidenceAssessment]
    outlook: QualifiedOutlook
    major_limitations: list[Limitation]
    evidence_ids: IDs

    @model_validator(mode="after")
    def reconcile(self):
        o = self.outlook
        if (o.policy_version != self.policy_version or not o.provisional or not o.missing_indicators
                or o.level != HiringOutlook.COMPETITIVE or o.confidence != ConfidenceLevel.LOW):
            raise ValueError("Demand alone cannot justify a stronger outlook")
        required = {"demand.total_relevant_unique", "compensation.salary", "skills.dataset_coverage"}
        if not required <= self.assessments.keys():
            raise ValueError("Missing confidence dimension")
        refs = set()
        demand = set()
        for key, item in self.assessments.items():
            if key != item.metric_id or item.assessment_id != "confidence:" + key:
                raise ValueError("Incorrect assessment key")
            refs.update(item.evidence_ids)
            if key.startswith("demand.") and item.available and not item.validation_warnings:
                demand.update(item.evidence_ids)
        if refs != set(self.evidence_ids) or not set(o.evidence_ids) <= demand:
            raise ValueError("Unverified outlook evidence")
        return self
