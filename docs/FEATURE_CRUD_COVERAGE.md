# AIGuard — Feature CRUD Coverage Matrix

| Feature | Seed data | Create | Read | Update | Delete/Archive | API tested | UI tested | Persistence | Authorization | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| **Policies** (`/app/policies`) | Yes (`seed_database`) | Yes (`POST /policies`) | Yes (`GET /policies`) | Yes (`PATCH /policies/{id}`) | N/A (disabled via `is_enabled=false` to preserve audit refs) | Yes | Yes | PostgreSQL | Admin only for write | `PASSED` |
| **Agent Registry** (`/app/agents`) | Yes (`seed_database`) | Yes (`POST /agents`) | Yes (`GET /agents`) | Yes (`PATCH /agents/{id}`) | N/A (disabled via `status=disabled` to preserve run history) | Yes | Yes | PostgreSQL | Admin only for write | `PASSED` |
| **Protected Tools** (`/app/tools`) | Yes (`seed_database`) | Yes (`POST /tools`) | Yes (`GET /tools`) | Yes (`PATCH /tools/{id}`) | N/A (disabled via `is_enabled=false` to preserve audit refs) | Yes | Yes | PostgreSQL | Admin only for write | `PASSED` |
| **Workspace Threads** (`/app/workspace`) | Yes (`ensure_agent_workspace`) | Yes (`POST /workspace/threads`) | Yes (`GET /workspace/threads/{id}`) | Yes (`PATCH /workspace/threads/{id}`) | Yes (`DELETE /workspace/threads/{id}`) | Yes | Yes | PostgreSQL | Tenant + owner/admin | `PASSED` |
| **AI Agent Runs** (`/app/runs`) | No (runtime-created) | Yes (`POST /runs`) | Yes (`GET /runs`, `GET /runs/{id}`) | Lifecycle (`cancel`, `resume`) | N/A (immutable execution record) | Yes | Yes | PostgreSQL | `run_tasks` capability | `PASSED` |
| **Approvals** (`/app/approvals`) | No (gateway-created) | Gateway-only | Yes (`GET /approvals`) | Controlled (`approve`, `reject`, single-use) | N/A (immutable decision record) | Yes | Yes | PostgreSQL | Approver/Admin | `PASSED` |
| **Audit Logs** (`/app/audit`) | Yes (`seed_database`) | System-only | Yes (`GET /audit`) | N/A (immutable hash chain) | N/A (immutable hash chain) | Yes | Yes | PostgreSQL | Tenant-scoped | `PASSED` |
| **Users & Roles** (`/app/users`) | Yes (`seed_database`) | Yes (`POST /users`, `/accounts/invite`) | Yes (`GET /users`) | Yes (`PATCH /users/{id}`) | N/A (deactivated via `is_active=false`) | Yes | Yes | PostgreSQL | Admin only | `PASSED` |
| **AI Providers** (`/app/providers`) | Config/DB | N/A | Yes (`GET /providers`) | Selection (`PUT /providers/select`) | N/A | Yes | Yes | PostgreSQL | `manage_integrations` | `PASSED` |
| **Security Test Lab** (`/app/tests`) | 13 scenarios | Run (`POST /security-tests/run`) | Yes (`GET /security-tests/runs`) | N/A | N/A | Yes | Yes | PostgreSQL | Authenticated | `PASSED` |
