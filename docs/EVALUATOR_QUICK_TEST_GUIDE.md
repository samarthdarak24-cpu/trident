# AIGuard — Evaluator Quick Test Guide

1. **Sign In**: Open `https://aiguard-web-gw5v.onrender.com/login` and sign in (`admin@aiguard.demo` / `demo1234`, or use the Evaluator login).
2. **Dashboard**: Confirm `/app` shows live agent, policy, approval, and audit metrics.
3. **Run Real AI-Agent Task (ALLOW)**: Open **AI Agent Runs** (`/app/runs`), submit `"List public GitHub repositories for octocat and summarize security posture"`, and confirm `Completed` with `ALLOW` (`WITHIN_ASSIGNED_SCOPE`) and verified receipt.
4. **Demonstrate DENY**: Open **Agent Workspace** (More -> `/app/workspace`), select `WorkspaceBot`, submit `"Check ticket T-101"`, and confirm `DENY` (`TOOL_NOT_ASSIGNED`) with zero tool execution.
5. **Demonstrate REQUIRE_APPROVAL & Reject**: In `/app/runs`, submit `"Send an email to security@example.com with subject Test and body Hello"` -> pauses at `Needs approval`. Open **Approvals** (`/app/approvals`) and click **Reject** -> confirms zero side effects.
6. **Verify Audit Chain**: Open **Audit Logs** (`/app/audit`) and verify `Chain valid`.
7. **Run Security Test Lab**: Open **Security Test Lab** (`/app/tests`), click **Run all scenarios**, and confirm `13/13 passed`.
8. **Test CRUD & Persistence**: Open **Policies** (`/app/policies`), toggle or create a policy, and refresh the browser (`F5`) to confirm PostgreSQL persistence.
