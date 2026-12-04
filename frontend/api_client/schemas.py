"""Validated response shapes used by the presentation layer."""

from datetime import datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class DTO(BaseModel):
    model_config = ConfigDict(extra="ignore")


class TokenDTO(DTO):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int


class HealthDTO(DTO):
    status: Literal["ok", "unavailable"]
    checks: dict[str, Literal["ok", "unavailable"]] | None = None


class UserDTO(DTO):
    id: UUID
    email: str
    role: Literal["admin", "analyst", "support"]


class ProductDTO(DTO):
    id: UUID
    external_product_id: str
    name: str
    category: str | None = None
    description: str | None = None


class ProductPageDTO(DTO):
    items: list[ProductDTO]
    next_cursor: UUID | None = None


class ReviewDTO(DTO):
    id: UUID
    product_id: UUID
    raw_text: str
    source_system: str
    reviewed_at: datetime | None = None
    enrichment_status: str | None = None
    prediction: dict[str, Any] | None = None
    summary: dict[str, Any] | None = None
    aspects: list[dict[str, Any]] = Field(default_factory=list)


class ReviewPageDTO(DTO):
    items: list[ReviewDTO]
    next_cursor: UUID | None = None


class AcceptedJobDTO(DTO):
    job_id: UUID
    state: str


class JobDTO(DTO):
    id: UUID
    kind: str
    state: str
    source_system: str
    input_count: int | None = None
    accepted_count: int | None = None
    rejected_count: int | None = None
    duplicate_count: int | None = None
    conflict_count: int | None = None
    result_count: int | None = None
    last_error_code: str | None = None
    created_at: datetime
    started_at: datetime | None = None
    ended_at: datetime | None = None


class JobPageDTO(DTO):
    items: list[JobDTO]
    next_cursor: UUID | None = None


class JobRecordDTO(DTO):
    row_number: int
    source_id: str | None = None
    outcome: Literal["accepted", "rejected", "duplicate", "conflict"]
    error_code: str | None = None
    record_id: UUID | None = None


class JobRecordPageDTO(DTO):
    items: list[JobRecordDTO]
    next_cursor: int | None = None


class MetricDTO(DTO):
    metric_id: str
    value: Decimal | None
    unit: Literal["reviews", "percent", "rating"]
    numerator: int | None = None
    denominator: int
    product_id: UUID | None = None
    aspect: str | None = None
    period: datetime | None = None
    status: Literal["available", "empty", "unavailable"]


class MetricsDTO(DTO):
    catalog: Literal["overview", "aspects", "trends", "compare"]
    filters: dict[str, Any]
    data_as_of: datetime
    query_version: str
    selection: str
    window: str
    rows: list[MetricDTO]


class CitationDTO(DTO):
    citation_id: str
    source_type: str | None = None
    source_id: str | None = None
    version: int | None = None
    chunk_id: str | None = None
    page: int | None = None
    filename: str | None = None
    product_id: str | None = None
    excerpt: str
    retrieval_paths: list[str] = Field(default_factory=list)


class IntelligenceDTO(DTO):
    intent: Literal["sql", "retrieval", "mixed", "unsupported"]
    status: str
    sql_metrics: MetricsDTO | None = None
    numeric_text: list[str] = Field(default_factory=list)
    qualitative_text: str | None = None
    citations: list[CitationDTO] = Field(default_factory=list)
    consulted_sources: list[CitationDTO] = Field(default_factory=list)
    extractive_evidence: list[dict[str, Any]] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    retrieval_run_id: UUID | None = None
    model_run_id: UUID | None = None


class DocumentDTO(DTO):
    id: UUID
    logical_document_key: str | None = None
    version: int | None = None
    product_id: UUID | None = None
    category: str
    filename: str
    is_approved: bool
    status: str
    effective_at: datetime | None = None
    expires_at: datetime | None = None
    page_count: int | None = None
    retired_at: datetime | None = None


class DocumentPageDTO(DTO):
    items: list[DocumentDTO]
    next_cursor: UUID | None = None


class DocumentUploadDTO(DTO):
    id: UUID
    job_id: UUID
    status: str


class DocumentApprovalDTO(DTO):
    id: UUID
    status: str
    is_approved: bool


class KnowledgeAnswerDTO(DTO):
    retrieval_run_id: UUID
    model_run_id: UUID | None = None
    answer: str
    status: str
    citations: list[CitationDTO] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class TicketDTO(DTO):
    id: UUID
    product_id: UUID
    issue_category: str | None = None
    status: str
    version: int


class TicketPageDTO(DTO):
    items: list[TicketDTO]
    next_cursor: UUID | None = None


class TicketCreatedDTO(DTO):
    id: UUID
    product_id: UUID
    status: str
    source_system: str


class SupportActionDTO(DTO):
    id: UUID
    action_id: UUID | None = None
    revision: int
    parent_action_id: UUID | None = None
    text: str
    status: str
    citations: list[CitationDTO] = Field(default_factory=list)


class TicketDetailDTO(TicketDTO):
    raw_text: str
    order_reference: str | None = None
    actions: list[SupportActionDTO] = Field(default_factory=list)
    decisions: list[dict[str, Any]] = Field(default_factory=list)
    events: list[dict[str, Any]] = Field(default_factory=list)


def current_revision(
    ticket_status: str, actions: list[SupportActionDTO], action: SupportActionDTO
) -> bool:
    return bool(
        ticket_status == "awaiting_approval"
        and action.status == "awaiting_approval"
        and actions
        and actions[-1].id == action.id
    )


class DecisionDTO(DTO):
    action_id: UUID
    revision: int
    decision: Literal["approve", "reject"]
    reason: str | None = None
    text_hash: str


class EvaluationDTO(DTO):
    id: UUID
    job_id: UUID
    suite_name: str
    suite_version: str
    state: str
    dataset_hash: str
    config_hash: str
    model_hash: str
    prompt_hashes: dict[str, str]
    metrics: dict[str, Any] | None = None
    case_count: int | None = None
    passed_count: int | None = None
    failed_count: int | None = None
    error_code: str | None = None
    created_at: datetime
    started_at: datetime | None = None
    ended_at: datetime | None = None


class EvaluationAcceptedDTO(DTO):
    evaluation_run_id: UUID
    job_id: UUID
    state: str


class EvaluationPageDTO(DTO):
    items: list[EvaluationDTO]
    next_cursor: UUID | None = None


class AuditEventDTO(DTO):
    id: UUID
    actor_id: UUID | None
    actor: str | None
    action: str
    occurred_at: datetime
    entity_type: str
    entity_id: UUID
    request_id: str
    metadata: dict[str, Any]


class AuditEventPageDTO(DTO):
    items: list[AuditEventDTO]
    next_cursor: UUID | None = None


class MonitorDTO(DTO):
    window: str
    job_counts_by_state: dict[str, int]
    evaluation_counts_by_state: dict[str, int]
    llm_calls: dict[str, Any]
    latency_unit: str
    token_source: str
