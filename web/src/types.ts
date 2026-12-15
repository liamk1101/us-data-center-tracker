// Types for data/published/*.json. Contract: docs/DATA_DICTIONARY.md.

export type Status = 'operating' | 'under_construction' | 'planned' | 'stopped';
export type RiskTier = 'low' | 'elevated' | 'high' | 'critical';

export interface Permit {
  type: string;
  agency: string;
  status: string;
  date?: string | null;
  source_id: string;
}
export interface Litigation {
  description: string;
  status: string;
  date?: string | null;
  source_id: string;
}
export interface RiskComponent {
  factor: string;
  group: string;
  points: number;
  evidence_source_ids: string[];
  note?: string | null;
}
export interface Conflict {
  field: string;
  values: { value: string | number | null; source_id: string }[];
  displayed_source_id: string;
  note?: string;
}

export interface Project {
  id: string;
  name?: string | null;
  aliases?: string[];
  developer?: string | null;
  operator?: string | null;
  owner?: string | null;
  end_user?: string | null;
  end_user_disclosed?: boolean | null;
  lat: number;
  lon: number;
  location_precision: 'exact' | 'parcel' | 'street' | 'municipality' | 'county';
  location_approximate?: boolean;
  address?: string | null;
  municipality?: string | null;
  county?: string | null;
  state: string;
  county_fips?: string | null;
  status: Status;
  status_detail?: string | null;
  stage?: string | null;
  status_as_of?: string | null;
  decision_date?: string | null;
  decision_date_precision?: 'day' | 'month' | 'year' | null;
  cost_announced_date_precision?: 'day' | 'month' | 'year' | null;
  cost_disclosed_usd?: number | null;
  cost_basis?: string | null;
  cost_announced_date?: string | null;
  cost_estimate_usd?: number | null;
  cost_estimate_by?: string | null;
  mw_it?: number | null;
  mw_facility?: number | null;
  mw_basis?: string | null;
  sq_ft?: number | null;
  acres?: number | null;
  buildings?: number | null;
  announced_date?: string | null;
  announced_date_is_expected?: boolean | null;
  application_date?: string | null;
  application_date_is_expected?: boolean | null;
  approval_date?: string | null;
  approval_date_is_expected?: boolean | null;
  construction_start_date?: string | null;
  construction_start_date_is_expected?: boolean | null;
  construction_end_date?: string | null;
  construction_end_date_is_expected?: boolean | null;
  zoning_path?: string | null;
  permits?: Permit[];
  utility?: string | null;
  iso_rto?: string | null;
  interconnection_status?: string | null;
  energization_status?: string | null;
  site_control?: string | null;
  power_status?: string | null;
  energization_date?: string | null;
  energization_date_is_expected?: boolean | null;
  energization_date_precision?: 'day' | 'month' | 'year' | null;
  prior_denial?: string | null;
  local_moratorium_ids?: string[];
  opposition_groups?: string[];
  litigation?: Litigation[];
  officials_opposed?: boolean | null;
  risk_score?: number | null;
  risk_tier?: RiskTier | null;
  risk_components?: RiskComponent[];
  data_completeness?: number | null;
  risk_unknown_inputs?: string[];
  signals?: string[];
  possible_stop?: boolean;
  field_sources?: Record<string, string[]>;
  sources?: string[];
  source_locators?: Record<string, string>;
  conflicts?: Conflict[];
  dataset_keys?: string[];
  review_flags?: string[];
  last_verified?: string | null;
}

export interface Source {
  id: string;
  url: string;
  publisher: string;
  title: string;
  pub_date?: string | null;
  pub_date_precision?: 'day' | 'month' | 'year' | null;
  retrieved_at: string;
  tier: 1 | 2 | 3;
  license?: string | null;
  evidence_excerpt?: string | null;
  kind?: 'dataset' | 'document' | 'geocoder';
}

/** One state action ("policy:TX:...") or local ban, moratorium or ballot measure ("local:OH:..."). */
export interface PolicyAction {
  id: string;
  level: 'state' | 'local';
  state: string;
  policy_type: string;
  jurisdiction?: string;
  fips?: string;
  county_fips?: string;
  scope?: string;
  start_date?: string;
  start_date_is_expected?: boolean;
  start_date_precision?: 'month' | 'year' | null;
  end_date?: string;
  end_date_precision?: 'month' | 'year' | null;
  duration?: string;
  exemption?: string[];
  min_mw?: number;
  active?: boolean;
  active_note?: string;
  source_ids: string[];
}

/** A state's headline status (its strongest active action) and every action on record. */
export interface StatePolicy {
  status: string;
  scope?: string;
  effective_date?: string;
  end_date?: string;
  as_of?: string;
  source_ids?: string[];
  actions: PolicyAction[];
}

export interface StateSummary {
  name: string;
  fips: string;
  counts?: Partial<Record<Status | 'stopped_last_12m', number>>;
  cost_disclosed_usd?: number;
  cost_disclosed_count?: number;
  pipeline_count?: number;
  mw_total?: number;
  mw_count?: number;
  high_or_critical?: number;
  policy?: StatePolicy | null;
  active_local_moratoria?: number;
}

export interface ChangeEntry {
  date: string;
  project_id: string;
  field: string;
  old?: unknown;
  new?: unknown;
  source_id?: string | null;
  applied_by: 'pipeline' | 'research_run' | 'human';
  correction?: boolean;
}

export interface Signal {
  id: string;
  url: string;
  outlet: string;
  date: string;
  headline: string;
  keyword_class: string;
  matched_project_ids: string[];
  match_confidence?: number;
  kind?: 'news' | 'government_page';
  state?: string;
  place?: string;
  status?: 'open' | 'resolved';
}

export interface Manifest {
  schema_version?: number;
  generated_at?: string;
  data_as_of?: string;
  last_checked?: string;
  files: Record<string, string>;
  context?: Record<string, { value_musd_saar?: number; month?: string; preliminary?: boolean; source_id?: string } | null>;
  attribution?: { text: string; url?: string }[];
  risk?: { version?: number; limited_data_threshold?: number; caps?: Record<string, number>; tiers?: Record<string, number> };
}

export interface TrackerData {
  manifest: Manifest;
  projects: Project[];
  sources: Record<string, Source>;
  states: Record<string, StateSummary>;
  changes: ChangeEntry[];
  signals: Signal[];
  policies: { state_policy?: { as_of?: string | null; states?: Record<string, StatePolicy | null>; status_values?: string[] }; local?: PolicyAction[] };
  geoStates: unknown;
  geoCounties: unknown | null; // lazily loaded unless inlined
}

declare global {
  interface Window {
    __TRACKER_DATA__?: { manifest: Manifest; files: Record<string, unknown> };
    __tracker?: unknown;
  }
}
