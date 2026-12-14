# Data dictionary

*Stub. Written in full in Phase 1, alongside the pydantic models.*

It will define every field of the project record (identity, location, status, size, dates, approvals and power, opposition and policy, risk, signals, provenance) and the supporting tables: `sources`, `jurisdiction_policies`, `state_policy` and `signals`.

Two rules apply to every field:

- Every non-null field links to at least one source ID (`field_sources`).
- Unknown values are stored as null and shown as "Not disclosed". Nothing is estimated or filled from memory.
