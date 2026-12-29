# ZHAR SEO Management Platform — REST API v1 Contracts

Base URL: `/api/v1` (Interactive OpenAPI docs available at `/docs` when backend is running.)

## Authentication
| Method | Endpoint | Purpose |
| --- | --- | --- |
| POST | `/auth/login` | Issue JWT access & refresh tokens |
| POST | `/auth/logout` | Revoke refresh token |
| POST | `/auth/refresh` | Rotate access & refresh tokens |
| POST | `/auth/forgot-password` | Generate password reset token |
| POST | `/auth/reset-password` | Reset password with token |
| POST | `/auth/accept-invite` | Accept invitation & create user |
| GET | `/auth/me` | Current authenticated user, roles & permissions |

## Websites & Integrations
| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/integrations/catalog` | Supported connectors & capability registry |
| GET | `/websites` | List authorized website workspaces |
| POST | `/websites` | Register new isolated website |
| GET | `/websites/{id}` | Website details & effective permissions |
| PATCH | `/websites/{id}` | Update website configuration / publishing mode |
| DELETE | `/websites/{id}` | Archive website |
| POST | `/websites/{id}/verify` | Verify domain ownership |
| GET | `/websites/{id}/overview` | SEO overview metrics, chart series, issues & activity |
| GET | `/websites/{id}/integrations` | List connected CMS integrations (masked secrets only) |
| POST | `/websites/{id}/integrations` | Validate, encrypt & connect CMS connector |
| DELETE | `/websites/{id}/integrations/{iid}` | Revoke & clear credentials |
| GET / POST | `/websites/{id}/members` | List or assign website-scoped team members |

## Team & Configurable RBAC
| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET / POST | `/team/roles` | List roles & permission catalog, or create custom role |
| PUT | `/team/roles/{id}/permissions` | Update role permission assignments dynamically |
| GET | `/team/users` | List platform users and their website assignments |
| GET / POST | `/team/invitations` | Manage user invitations |

## SEO & Technical SEO
| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET / POST | `/websites/{id}/pages` | Paginated, filtered page inventory & page creation |
| GET | `/websites/{id}/pages/export` | Export pages SEO CSV |
| POST | `/websites/{id}/pages/bulk` | Bulk index/noindex/default/sitemap actions |
| GET / PUT | `/pages/{id}/seo` | Retrieve or publish/draft/submit page SEO |
| GET / PUT | `/websites/{id}/settings` | Global SEO defaults |
| GET / PUT | `/pages/{id}/social` | Open Graph & Twitter/X metadata |
| GET | `/schemas/templates` | Schema.org JSON-LD template library |
| POST | `/schemas/validate` | Live JSON-LD syntax & property validation |
| GET / POST | `/websites/{id}/schemas` | List or create schema overrides |
| PUT | `/schemas/{id}` | Update/publish schema config |
| GET / POST | `/websites/{id}/redirects` | Redirects CRUD + duplicate/loop/chain analysis |
| PATCH / DELETE | `/redirects/{id}` | Update or delete redirect |
| POST | `/websites/{id}/redirects/import` | Bulk CSV redirect import |
| GET | `/websites/{id}/redirects/export` | Export redirects CSV |
| GET / PUT | `/websites/{id}/robots` | Robots.txt editor, version history, high-risk rule guard |
| POST | `/websites/{id}/robots/validate` | Validate robots.txt syntax & warnings |
| GET | `/websites/{id}/sitemap` | Dynamic XML sitemap & page inclusion list |
| PUT | `/websites/{id}/sitemap/settings` | Toggle auto-generate, indexable-only, sitemap index |
| PUT | `/websites/{id}/sitemap/urls` | Toggle individual page sitemap inclusion |
| POST | `/websites/{id}/sitemap/generate` | Regenerate dynamic XML sitemap |

## Audits, Publishing & History
| Method | Endpoint | Purpose |
| --- | --- | --- |
| POST / GET | `/websites/{id}/audits` | Run manual audit or list audit history |
| GET | `/audits/{id}` | Audit score, category scores & previous-audit diff |
| GET | `/audits/{id}/issues` | Grouped and per-URL audit issues |
| GET / POST | `/websites/{id}/audit-schedules` | Recurring audit schedules |
| POST | `/publishing/submit` | Submit change into direct or approval workflow |
| GET | `/publishing/jobs` | List publishing & approval jobs |
| PUT | `/publishing/jobs/{id}/revise` | Revise draft (invalidates prior version approval) |
| POST | `/publishing/jobs/{id}/approve` | Approve exact payload hash (& optionally publish) |
| POST | `/publishing/jobs/{id}/reject` | Reject with reviewer comments |
| POST | `/publishing/jobs/{id}/publish` | Execute approved publishing job |
| POST | `/publishing/jobs/{id}/retry` | Retry failed publishing job |
| POST | `/publishing/jobs/{id}/rollback` | Restore prior snapshot (immutable log) |
| GET | `/websites/{id}/history` | Immutable UTC activity & version log |
| POST | `/history/{id}/rollback` | Rollback snapshot as a new history row |
