## Epic: Guardrails, Validation, Logs, and Metrics

### Objective
Improve reliability via JSON schema validation for semantic extraction, structured logging, and lightweight metrics.

### Outcomes
- Extractor output is validated; invalid outputs handled gracefully.
- Structured logs for requests, responses (redacted), and errors.
- Basic metrics for request counts, latencies, and model usage.

### Tasks
- [x] Define Pydantic models / JSONSchema for extractor outputs.
- [x] Validate LLM output; on failure, retry or degrade safely.
- [x] Add request/response logging with redaction of secrets/PII.
- [x] Add counters/histograms for key endpoints and LLM calls.
- [x] Expose `/metrics` (optional) or log metrics for scraping.
- [x] Include trace/trace_id across API logs for a turn.

### Acceptance Criteria
- [x] Malformed extractor output does not crash the flow; is logged and corrected.
- [x] Logs show traceable turns with minimal noise.
- [x] Metrics visible via logs or a `/metrics` endpoint.

### Dependencies
- Semantic extractor; conversation loop.

