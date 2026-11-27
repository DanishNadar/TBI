# Versioned JSON contracts for opportunities, markets, customer insights, and model performance. Shapes follow Terrata's conventions (src/types/api.ts, src/types/events.ts): responses wrap data in {data, meta}; geometry is GeoJSON with [lng, lat]; confidence uses HIGH/MEDIUM/LOW/EMERGING labels with weighted factors; evidence items carry their source. Customer identifiers are pseudonyms; raw customer IDs never leave the pipeline.

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

SCHEMA_VERSION = "1.0.0"

ConfidenceLabel = Literal["HIGH", "MEDIUM", "LOW", "EMERGING"]
OpportunityCategory = Literal["customer", "product", "market"]
OpportunityType = Literal["customer_growth", "customer_retention", "cross_sell", "segment_product_demand", "product_bundle",
                          "market_growth", "market_category", "market_investigate"]


class GeoPoint(BaseModel):
    type: Literal["Point"] = "Point"
    coordinates: tuple[float, float] = Field(description="[lng, lat] of the country label point")


class Target(BaseModel):
    kind: Literal["customer", "product", "segment", "market", "market_category", "product_pair"]
    customerRef: str | None = Field(None, description="Pseudonymous customer reference (not the raw customer ID)")
    productId: str | None = None
    productDescription: str | None = None
    relatedProductId: str | None = None
    relatedProductDescription: str | None = None
    segment: str | None = None
    category: str | None = None
    countryCode: str | None = Field(None, description="ISO 3166-1 alpha-3")
    countryCodeAlpha2: str | None = None
    countryName: str | None = None
    geometry: GeoPoint | None = None


class ScoreComponent(BaseModel):
    name: str
    value: float = Field(description="Normalized component value in [0, 1]")
    weight: float
    contribution: float = Field(description="weight x value x 100 (points of the 0-100 score)")
    rawValue: float | None = None
    rawUnit: str | None = None


class Score(BaseModel):
    value: float = Field(ge=0, le=100)
    scale: str = "0-100 priority index (relative rank within its opportunity type; not a probability)"
    definition: str
    components: list[ScoreComponent]


class PredictedOutcome(BaseModel):
    metric: str
    value: float
    unit: str
    horizonDays: int | None = None
    intervalLow: float | None = None
    intervalHigh: float | None = None
    intervalLevel: float | None = None


class EvidenceItem(BaseModel):
    evidenceType: Literal["observed", "model", "association", "context"]
    label: str
    value: float | str | None = None
    unit: str | None = None
    source: str


class ConfidenceFactor(BaseModel):
    name: str
    value: float
    weight: float
    contribution: float


class Confidence(BaseModel):
    label: ConfidenceLabel
    score: float = Field(ge=0, le=100)
    factors: list[ConfidenceFactor]


class EstimatedValue(BaseModel):
    value: float
    unit: str = "USD"
    description: str
    assumptions: list[str]


class AnalysisPeriod(BaseModel):
    dataFrom: str
    dataTo: str
    scoredAsOf: str


class Opportunity(BaseModel):
    schemaVersion: str = SCHEMA_VERSION
    id: str
    type: OpportunityType
    category: OpportunityCategory
    title: str
    rank: int
    target: Target
    score: Score
    predictedOutcome: PredictedOutcome | None = None
    evidence: list[EvidenceItem]
    explanation: str
    confidence: Confidence
    uncertainty: str
    limitations: list[str]
    suggestedAction: str
    estimatedValue: EstimatedValue | None = None
    evidenceType: Literal["demonstrated", "predicted", "speculative"]
    modelVersion: str
    models: list[str]
    analysisPeriod: AnalysisPeriod
    generatedAt: str


class MarketSummary(BaseModel):
    schemaVersion: str = SCHEMA_VERSION
    countryCode: str
    countryCodeAlpha2: str | None
    countryName: str
    region: str
    geometry: GeoPoint | None
    revenue: float
    revenueShare: float
    customers: int
    orders: int
    avgOrderValue: float | None
    repeatRate: float | None
    repeatRateInterval: tuple[float | None, float | None]
    forecastNextQuarter: float | None = None
    forecastInterval: tuple[float | None, float | None] | None = None
    marketScore: float | None = None
    marketCluster: str | None = None
    context: dict[str, float | None]
    topCategories: list[dict]
    opportunityIds: list[str]
    dataQuality: str


class ApiEnvelope(BaseModel):
    data: object
    meta: dict
