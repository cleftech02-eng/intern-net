# Endpoint probe

- base URL: `http://127.0.0.1:8011`
- health: 200
- login: 200
- routes called: 87

| method | path | tag | status |
| --- | --- | --- | --- |
| GET | `/api/health` | system | 200 |
| GET | `/api/v1/applications` | placement | 200 |
| POST | `/api/v1/applications` | placement | 422 |
| POST | `/api/v1/applications/{application_id}/withdraw` | placement | 404 |
| GET | `/api/v1/auth/email/config` | authentication (test) | 200 |
| POST | `/api/v1/auth/email/test` | authentication (test) | 422 |
| POST | `/api/v1/auth/google` | invite authentication | 422 |
| GET | `/api/v1/auth/google/config` | authentication | 200 |
| POST | `/api/v1/auth/google/session` | authentication | 422 |
| POST | `/api/v1/auth/google/test-session` | authentication (test) | 422 |
| POST | `/api/v1/auth/google/test-signup` | authentication (test) | 422 |
| GET | `/api/v1/auth/invitations` | authentication | 200 |
| POST | `/api/v1/auth/invitations` | authentication | 422 |
| POST | `/api/v1/auth/invitations/accept` | authentication | 422 |
| GET | `/api/v1/auth/invitations/verify` | authentication | 422 |
| POST | `/api/v1/auth/invitations/{invitation_id}/revoke` | authentication | 404 |
| POST | `/api/v1/auth/login` | authentication | 422 |
| POST | `/api/v1/auth/logout` | authentication | 200 |
| POST | `/api/v1/auth/password-reset/confirm` | authentication | 422 |
| POST | `/api/v1/auth/password-reset/request` | authentication | 422 |
| POST | `/api/v1/auth/refresh` | authentication | 422 |
| POST | `/api/v1/auth/register` | authentication | 422 |
| POST | `/api/v1/auth/send-code` | invite authentication | 422 |
| POST | `/api/v1/auth/signup` | invite authentication | 422 |
| POST | `/api/v1/auth/verify-code` | invite authentication | 422 |
| POST | `/api/v1/auth/verify-otp` | authentication | 422 |
| GET | `/api/v1/career-tracks` | career tracks | 200 |
| GET | `/api/v1/career-tracks/{slug}` | career tracks | 404 |
| GET | `/api/v1/companies` | placement | 200 |
| PATCH | `/api/v1/internship/attempts/{attempt_id}` | internship | 404 |
| POST | `/api/v1/internship/attempts/{attempt_id}/review` | internship | 404 |
| POST | `/api/v1/internship/attempts/{attempt_id}/withdraw` | internship | 404 |
| GET | `/api/v1/internship/me` | internship | 200 |
| GET | `/api/v1/internship/tasks` | internship | 200 |
| POST | `/api/v1/internship/tasks/{task_id}/attempts` | internship | 404 |
| GET | `/api/v1/internship/tools` | internship | 200 |
| GET | `/api/v1/manager/agents` | manager | 200 |
| GET | `/api/v1/manager/decisions` | manager | 200 |
| POST | `/api/v1/manager/review` | manager | 200 |
| GET | `/api/v1/manager/status` | manager | 200 |
| POST | `/api/v1/manager/tick` | manager | 200 |
| GET | `/api/v1/messages` | messages | 200 |
| POST | `/api/v1/messages` | messages | 422 |
| GET | `/api/v1/notifications` | notifications | 200 |
| POST | `/api/v1/notifications/read-all` | notifications | 200 |
| POST | `/api/v1/notifications/{notification_id}/read` | notifications | 404 |
| GET | `/api/v1/opportunities` | placement | 200 |
| GET | `/api/v1/opportunities/{opportunity_id}` | placement | 404 |
| GET | `/api/v1/performance` | performance | 200 |
| GET | `/api/v1/performance/appeals` | performance | 200 |
| GET | `/api/v1/performance/reports` | performance | 200 |
| POST | `/api/v1/performance/{record_id}/appeal` | performance | 422 |
| GET | `/api/v1/portfolio` | portfolio | 200 |
| POST | `/api/v1/portfolio/entries` | portfolio | 404 |
| PATCH | `/api/v1/portfolio/entries/{entry_id}` | portfolio | 404 |
| GET | `/api/v1/portfolio/entries/{entry_id}/export` | portfolio | 404 |
| GET | `/api/v1/portfolio/public/{slug}` | portfolio | 404 |
| GET | `/api/v1/programmes` | programmes | 200 |
| POST | `/api/v1/programmes` | programmes | 422 |
| GET | `/api/v1/programmes/current` | programmes | 200 |
| PATCH | `/api/v1/programmes/current` | programmes | 200 |
| POST | `/api/v1/programmes/current/next-project` | programmes | 200 |
| GET | `/api/v1/programmes/current/projects` | programmes | 200 |
| GET | `/api/v1/projects` | projects | 200 |
| POST | `/api/v1/projects` | projects | 201 |
| GET | `/api/v1/projects/{project_id}` | projects | 404 |
| PATCH | `/api/v1/projects/{project_id}` | projects | 404 |
| GET | `/api/v1/tasks` | tasks | 200 |
| GET | `/api/v1/tasks/{task_id}` | tasks | 404 |
| PATCH | `/api/v1/tasks/{task_id}` | tasks | 404 |
| POST | `/api/v1/tasks/{task_id}/comments` | tasks | 422 |
| POST | `/api/v1/tasks/{task_id}/review` | tasks | 404 |
| POST | `/api/v1/tasks/{task_id}/submit` | tasks | 422 |
| GET | `/api/v1/teams` | teams | 200 |
| POST | `/api/v1/teams` | teams | 422 |
| POST | `/api/v1/teams/join` | teams | 422 |
| GET | `/api/v1/teams/{team_id}` | teams | 404 |
| GET | `/api/v1/teams/{team_id}/members` | teams | 404 |
| GET | `/api/v1/users/me` | users | 200 |
| PATCH | `/api/v1/users/me` | users | 200 |
| GET | `/api/v1/users/me/dashboard` | users | 200 |
| GET | `/api/v1/users/me/experience-record` | users | 200 |
| POST | `/api/v1/users/me/onboarding` | users | 422 |
| GET | `/api/v1/workplace` | workplace | 200 |
| GET | `/api/v1/workplace/activity` | workplace | 200 |
| GET | `/api/v1/workplace/events` | workplace | 200 |
| POST | `/api/v1/workplace/events/{event_id}/resolve` | workplace | 404 |

## Counts

- 2xx: 40
- 3xx: 0
- 4xx: 47
- 5xx: 0
- transport: 0
