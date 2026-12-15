"""Core records (brief section 3). The unit is a project/campus, not a building.

Rules enforced here and in tests:
- Every non-null field of a Project has at least one source id in `field_sources`.
- Unknown values stay None (shown as "Not disclosed"); nothing is estimated or filled from memory.
"""

from __future__ import annotations

from datetime import date, datetime

Date = date  # alias: some models have a field named `date`
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_serializer

Status = Literal["operating", "under_construction", "planned", "stopped"]
Stage = Literal["announced", "application_filed", "approved", "permits_issued", "site_work", "vertical", "energized"]
Precision = Literal["exact", "parcel", "street", "municipality", "county"]
ZoningPath = Literal["by_right", "rezoning", "conditional_use", "annexation", "unknown"]
SiteControl = Literal["owned", "under_contract", "none", "unknown"]   # none: a source says the site is not bought or held
PowerStatus = Literal["energized", "secured", "in_queue", "not_secured", "paused"]
StatePolicyType = Literal["in_effect_pause", "existing_pause", "pledged_pause", "conditional_moratorium_pledged",
                          "tax_incentive_pause", "tightening_expected", "grid_energization_pause"]
LocalPolicyType = Literal["ban", "moratorium", "ballot_measure_passed", "ballot_measure_pending"]
Exemption = Literal["pending_applications", "approved_projects", "under_construction", "by_right_projects"]
Tier = Literal[1, 2, 3]
AppliedBy = Literal["pipeline", "research_run", "human"]
DatePrecision = Literal["day", "month", "year"]
# A date stated only as a month or a year ("completion expected in 2028") is stored as the first day
# of that period with `<field>_precision` set, and shown as "2028" or "Mar 2028". No day is invented.
DATED_FIELDS = ("announced_date", "application_date", "approval_date", "construction_start_date",
                "construction_end_date", "decision_date", "cost_announced_date", "energization_date")

# Fields that are bookkeeping, not facts: they need no source.
NON_FACT_FIELDS = {
    "id", "field_sources", "sources", "source_locators", "conflicts", "change_log", "signals",
    "risk_score", "risk_tier", "risk_components", "risk_unknown_inputs", "data_completeness", "last_verified",
    "local_moratorium_ids",
    "possible_stop", "location_approximate", "dataset_keys", "review_flags",
}


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Source(Strict):
    id: str
    url: str
    publisher: str
    title: str
    pub_date: date | None = None          # None only when the publisher states no date
    pub_date_precision: DatePrecision | None = None   # set when the publisher gives only a month or year
    retrieved_at: datetime
    tier: Tier
    license: str | None = None
    evidence_excerpt: str | None = None    # verbatim, under 30 words
    kind: Literal["dataset", "document", "geocoder"] = "document"


class Permit(Strict):
    type: str
    agency: str
    status: str
    date: Date | None = None
    source_id: str


class Litigation(Strict):
    description: str
    status: str
    date: Date | None = None
    source_id: str


class RiskComponent(Strict):
    factor: str
    group: str
    points: float
    evidence_source_ids: list[str]
    note: str | None = None


class Policy(Strict):
    """A state action (pause, pledge, tax-incentive change...) or a local ban, moratorium or ballot measure."""
    id: str                                  # "policy:TX:slug" (state) or "local:OH:slug" (local)
    level: Literal["state", "local"]
    state: str
    policy_type: StatePolicyType | LocalPolicyType
    jurisdiction: str | None = None          # local only, e.g. "Delhi Charter Township"
    fips: str | None = None                  # county GEOID when the jurisdiction is a county
    county_fips: str | None = None           # county containing the jurisdiction (for map shading)
    scope: str | None = None
    start_date: date | None = None           # took effect, adopted, or (for a pledge) was made
    start_date_is_expected: bool = False
    start_date_precision: DatePrecision | None = None
    end_date: date | None = None
    end_date_precision: DatePrecision | None = None
    duration: str | None = None              # as stated, e.g. "one year", "180 days"
    exemption: list[Exemption] = Field(default_factory=list)
    min_mw: float | None = None              # applies only at or above this size, when the source says so
    active: bool = True
    active_note: str | None = None
    field_sources: dict[str, list[str]] = Field(default_factory=dict)
    source_ids: list[str] = Field(default_factory=list)
    conflicts: list["Conflict"] = Field(default_factory=list)
    last_verified: datetime | None = None


class ConflictValue(Strict):
    value: str | float | int | None
    source_id: str


class Conflict(Strict):
    field: str
    values: list[ConflictValue]
    displayed_source_id: str
    note: str = "sources differ"


class ChangeLogEntry(Strict):
    date: datetime
    project_id: str
    field: str
    old: object = None
    new: object = None
    source_id: str | None = None
    applied_by: AppliedBy
    correction: bool = False        # the tracker had read the source wrongly; nothing changed at the site itself

    @model_serializer(mode="wrap")
    def _omit_false(self, handler):
        d = handler(self)
        if not d["correction"]:
            del d["correction"]
        return d


Policy.model_rebuild()


class Project(Strict):
    # Identity
    id: str
    name: str | None = None
    aliases: list[str] = Field(default_factory=list)
    developer: str | None = None
    operator: str | None = None
    owner: str | None = None
    end_user: str | None = None
    end_user_disclosed: bool | None = None
    # Location
    lat: float
    lon: float
    location_precision: Precision
    location_approximate: bool = False
    address: str | None = None
    municipality: str | None = None
    county: str | None = None
    state: str                       # USPS code
    county_fips: str | None = None
    # Status
    status: Status
    status_detail: str | None = None
    stage: Stage | None = None
    status_as_of: date | None = None
    # Size
    cost_disclosed_usd: float | None = None
    cost_basis: str | None = None
    cost_announced_date: date | None = None
    cost_announced_date_precision: DatePrecision | None = None
    cost_estimate_usd: float | None = None
    cost_estimate_by: str | None = None
    mw_it: float | None = None
    mw_facility: float | None = None
    mw_basis: str | None = None
    sq_ft: float | None = None
    acres: float | None = None
    buildings: int | None = None
    # Dates (each with an expected flag)
    announced_date: date | None = None
    announced_date_is_expected: bool | None = None
    announced_date_precision: DatePrecision | None = None
    application_date: date | None = None
    application_date_is_expected: bool | None = None
    application_date_precision: DatePrecision | None = None
    approval_date: date | None = None
    approval_date_is_expected: bool | None = None
    approval_date_precision: DatePrecision | None = None
    construction_start_date: date | None = None
    construction_start_date_is_expected: bool | None = None
    construction_start_date_precision: DatePrecision | None = None
    construction_end_date: date | None = None
    construction_end_date_is_expected: bool | None = None
    construction_end_date_precision: DatePrecision | None = None
    decision_date: date | None = None              # denial / withdrawal / cancellation date for stopped
    decision_date_precision: DatePrecision | None = None
    # Approvals and power
    zoning_path: ZoningPath | None = None
    permits: list[Permit] = Field(default_factory=list)
    utility: str | None = None
    iso_rto: str | None = None
    interconnection_status: str | None = None
    energization_status: str | None = None
    power_status: PowerStatus | None = None
    energization_date: date | None = None
    energization_date_is_expected: bool | None = None
    energization_date_precision: DatePrecision | None = None
    site_control: SiteControl | None = None
    # Opposition and policy
    local_moratorium_ids: list[str] = Field(default_factory=list)
    opposition_groups: list[str] = Field(default_factory=list)
    litigation: list[Litigation] = Field(default_factory=list)
    officials_opposed: bool | None = None
    prior_denial: str | None = None    # an earlier denial or withdrawal at this site, or of this developer here
    # Risk (Phase 3)
    risk_score: float | None = None
    risk_tier: Literal["low", "elevated", "high", "critical"] | None = None
    risk_components: list[RiskComponent] = Field(default_factory=list)
    risk_unknown_inputs: list[str] = Field(default_factory=list)   # inputs no source states: score 0, lower completeness
    data_completeness: float | None = None
    # Signals (Phase 4)
    signals: list[str] = Field(default_factory=list)
    possible_stop: bool = False
    # Provenance
    field_sources: dict[str, list[str]] = Field(default_factory=dict)
    sources: list[str] = Field(default_factory=list)
    source_locators: dict[str, str] = Field(default_factory=dict)   # source_id -> element-level URL
    conflicts: list[Conflict] = Field(default_factory=list)
    dataset_keys: list[str] = Field(default_factory=list)           # e.g. "osm:way/123", "epoch:Colossus 2"
    review_flags: list[str] = Field(default_factory=list)           # e.g. "possible_duplicate:dc-xxxx"
    last_verified: datetime | None = None   # when a research run last accepted a fact (UTC)


def fact_fields(p: Project) -> dict[str, object]:
    """Non-null fact fields of a project (the ones that need a source)."""
    out = {}
    for k, v in p.model_dump().items():
        if k in NON_FACT_FIELDS or k.endswith(("_is_expected", "_precision")) or k == "end_user_disclosed":
            continue
        if v is None or v == [] or v == {}:
            continue
        out[k] = v
    return out
