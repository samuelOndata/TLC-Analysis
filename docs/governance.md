# Security & Governance

## 1. Least-Privilege PostgreSQL Roles
We enforce strict boundaries to prevent accidental corruption or unauthorized access:
| Role | Access Rights |
| :--- | :--- |
| `loader` | INSERT/UPDATE/DELETE on `bronze` only. Cannot see `silver` or `gold`. |
| `transformer` | SELECT on `bronze`, ALL on `silver` and `gold` (used by dbt). |
| `superset_reader` | SELECT only on the governed `analytics` schema; no direct Gold access. |
| `ai_readonly` | SELECT only on `analytics` views. **No access to `gold` or `bronze`**. |

The database initialisation and grants are defined in `infra/init-scripts/`. The `superset-db-init` Compose service reapplies `03_grant_permissions.sql` on startup, so the analytics-only boundary also reaches an existing warehouse volume. The grants revoke Superset's Gold access and its future default grants, so dashboards must use curated analytics models. Treat these boundaries as the intended configuration until the permissions have been exercised and recorded in a reproducible check. The LLM application is not yet present in the repository, so its effective access boundary remains to be demonstrated.

The monthly `approved_for_decisions` flag currently requires a non-empty fact month, reconciliation with the loaded ingestion manifest, and the configured minimum valid-trip rate. It is a data-quality approval signal, not a record of the outcome of every dbt test. Decision dashboards must use approved analytics models; the data-quality dashboard must retain unapproved months so problems remain visible.

## 2. Secrets Management
*   Passwords and API keys are never committed. 
*   They are stored in `.env` (which is in `.gitignore`).
*   A `.env.example` is provided as a template.
*   Docker Compose injects these variables at runtime.

## 3. Ethical Use & Limitations
*   **Geographic Fairness**: Under-covered zones (e.g., Staten Island) might appear to have low demand, but this could be due to a lack of taxi supply, not a lack of need.
*   **Proxy Metrics**: We measure "trip distance" and "revenue", but we cannot measure "profitability" (we don't know driver costs) or "rider identity" (no PII).
*   **Planned LLM Guardrails**: The intended AI design restricts access to approved, parameterised queries over analytics models. The application and its guardrails still need implementation and demonstration.
