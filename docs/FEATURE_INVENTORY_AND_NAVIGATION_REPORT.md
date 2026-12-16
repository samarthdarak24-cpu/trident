# AIGuard — Feature Inventory & Navigation Report

**Date:** 2026-12-16  
**Frontend:** `client/src/App.jsx`, `client/src/components/Sidebar.jsx`

## 1. Navigation Classification
| Route | Label | Placement | Roles | Notes |
|---|---|---|---|---|
| `/` | Landing | Public | All | Business-facing problem, gateway diagram, interactive demo, CTAs |
| `/how-it-works`, `/platform`, `/faq` | Public Docs | Public | All | Architecture & FAQ |
| `/login`, `/register`, `/forgot-password` | Auth | Public | All | Email/password login, company registration, demo login (dev/demo only) |
| `/app` | Dashboard | **Primary Nav (1)** | Authenticated | Security overview, metrics, trends, agent summary |
| `/app/runs` | AI Agent Runs | **Primary Nav (2)** | Authenticated | Submit tasks, inspect plans, steps, gateway decisions, SSE timeline |
| `/app/gateway` | Security Gateway | **Primary Nav (3)** | Authenticated | Live policy evaluation simulator & request log |
| `/app/policies` | Policies | **Primary Nav (4)** | Authenticated | Policy rules, priorities, versions, enable/disable |
| `/app/approvals` | Approvals | **Primary Nav (5)** | Authenticated | Single-use, argument-bound human approval queue |
| `/app/tools` | Tools & Integrations | **Primary Nav (6)** | Authenticated | Protected tool registry & enable/disable |
| `/app/audit` | Audit Logs | **Primary Nav (7)** | Authenticated | Immutable SHA-256 hash-chained audit trail & integrity check |
| `/app/tests` | Security Test Lab | **Primary Nav (8)** | Authenticated | 13 bounded security regression scenarios |
| `/app/workspace` | Agent Workspace | **More** | Authenticated | Conversational agent using Unified Provider Manager |
| `/app/reports` | Reports | **More** | Authenticated | Evidence export & compliance summary |
| `/app/agents` | Agent Registry | **More** | Authenticated | Registered agents, tool assignments, status |
| `/app/providers` | AI Providers | **More (Admin only)** | `admin`/`company_admin`/`platform_admin` | OpenRouter, Gemini, Ollama status, testing, selection |
| `/app/connectors`, `/app/integrations` | Integration Centre / Overview | **More (Admin only)** | `admin`/`company_admin`/`platform_admin` | GitHub, Google Workspace, MCP, Resend status |
| `/app/users` | Users & Roles | **More (Admin only)** | `admin`/`company_admin`/`platform_admin` | Tenant user & role management |
| `/app/settings` | Settings | **Footer** | Authenticated | Profile, password, session, system health |
| `/app/evaluator` | Evaluator Workspace | **Role-scoped** | `evaluator` | Replaces Security Test Lab link for `evaluator` role; hidden from ordinary business nav |
