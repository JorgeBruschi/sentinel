# GitHub Issues (DRY-RUN) — Brainstorming - Sync 02

> **NOTHING CREATED ON GITHUB.** This is a review draft.
> Target repo: `luanmorenommaciel/sentinel` (matches `git remote origin`)
> Source: [`2026-05-25-brainstorming-sync-02.md`](./2026-05-25-brainstorming-sync-02.md)
> Authenticated as: `viniap` (write access confirmed) · Existing issues: #1, #3 → next number will be **#4**
> Assignee policy: **assign known usernames** (`viniap` = Vinícius, `victoru2` = Victor); all other owners named in body only.

## Username Mapping

| Person (from notes) | GitHub | Assignable? |
|---|---|---|
| Vinícius Peres | `viniap` | ✅ |
| Victor Urquiola (Vurquiola/Juan) | `victoru2` | ✅ |
| Caio Reis | *unknown* | ❌ body only |
| Adilson | *unknown* | ❌ body only |
| Ruan Pomponet | *unknown* | ❌ body only |
| Lucas Tancredi | *unknown* | ❌ body only |
| Alex Botelho | *unknown* | ❌ body only |

---

## Dependency Graph

```
#4  A7  Define platform scope ────────────────┐ (CRITICAL — unblocks generator)
                                               ├──► #9  A1 Go data generator ──┐
#7  A2  Deploy ClickHouse ──► #8 A3 ClickHouse integration ───────────────────┤
#5  A8  Choose PM tool ──► #6 A6 Set up issue tracking                         ├──► #11 A5 Present to Luan
#10 A4  Docs + KB structure (cross-cutting) ──────────────────────────────────┘     (MILESTONE)

#12 A9  Study agent orchestration framework (CrewAI/LangGraph/Agno) — research spike,
        informed by #4 scope; feeds the future agent-layer (detector/diagnoser/healer) work
```

## Creation Order (topological)

| Seq | # (planned) | Action | Title | Priority | Blocked by | Assignees |
|---|---|---|---|---|---|---|
| 1 | #4 | A7 | Define Sentinel platform scope | critical | — | `viniap` |
| 2 | #5 | A8 | Decide project management tool (GitHub Projects vs Trello) | low | — | — |
| 3 | #6 | A6 | Set up GitHub Issues/Projects for task tracking | medium | #5 | — |
| 4 | #7 | A2 | Provision shared infra & deploy ClickHouse (ClickStack) | high | — | — |
| 5 | #8 | A3 | ClickHouse integration & team ramp-up | high | #7 | `victoru2` |
| 6 | #9 | A1 | Build Go OpenTelemetry data generator (logs/metrics/traces) | high | #4 | `viniap` |
| 7 | #10 | A4 | Create documentation & KB structure in repo | medium | #6 (soft) | — |
| 8 | #11 | A5 | Present progress & architecture plan to Luan | high | #4, #7, #9 | `viniap` |
| 9 | #12 | A9 | Study agent orchestration framework (CrewAI/LangGraph/Agno) | medium | #4 (soft) | — |

> Planned numbers assume no other issues are opened first. The actual blocker references will be back-filled with real numbers at creation time.

---

## Issue #4 — A7 · Define Sentinel platform scope
- **Labels:** `priority:critical`, `scope`, `blocker`
- **Assignees:** `viniap`
- **Owner (notes):** Team — Vinícius to facilitate
- **Blocked by:** none · **Blocks:** #9 (generator), informs #7/#8

**Body:**
```markdown
## Context
The single most critical unresolved item from Brainstorming - Sync 02. The current
direction ("generate events") is too broad; the data generator risks being built
toward the wrong targets until scope is pinned down.

## Goal
Define the Sentinel platform scope:
- Which logs / events from a standard platform architecture should be captured.
- Which platform components Sentinel should **generate** events for vs. **consume** events from.

## Acceptance Criteria
- [ ] Documented list of in-scope telemetry signals (logs, metrics, traces) and their sources.
- [ ] Clear generate-vs-consume boundary for each component.
- [ ] Scope reviewed/validated in the Luan session (see #11).
- [ ] Decision recorded in the repo KB (see #10).

## References
- Meeting notes: meetings/notes/2026-05-25-brainstorming-sync-02.md (A7, Q1, Q2)
- Open questions Q1 & Q2 (both blockers)
```

---

## Issue #5 — A8 · Decide project management tool (GitHub Projects vs Trello)
- **Labels:** `priority:low`, `process`
- **Assignees:** none
- **Owner (notes):** TBD
- **Blocked by:** none · **Blocks:** #6

**Body:**
```markdown
## Context
Low-stakes decision flagged in Sync 02. Should not delay execution, but needs an owner
and a quick call so tracking is consistent.

## Goal
Evaluate GitHub Projects vs. Trello and pick the team's project-management tool.

## Acceptance Criteria
- [ ] Short comparison (GitHub Projects vs Trello) for this team's needs.
- [ ] Decision made and announced to the team.
- [ ] Owner assigned.

## References
- Meeting notes: A8, Q3
```

---

## Issue #6 — A6 · Set up GitHub Issues/Projects for task tracking
- **Labels:** `priority:medium`, `process`
- **Assignees:** none
- **Owner (notes):** TBD
- **Blocked by:** #5

**Body:**
```markdown
## Context
The repo already has issues in use; this formalizes the tracking setup once the PM-tool
decision (#5) is made.

## Goal
Stand up the agreed task-tracking workflow (labels, board/columns, conventions).

## Acceptance Criteria
- [ ] Standard label set created (priority, area/type).
- [ ] Board/Project configured (if GitHub Projects chosen in #5).
- [ ] Issue/PR conventions documented in the KB (#10).
- [ ] Existing action items (#4–#11) tracked on the board.

## Dependencies
- Blocked by #5 (tool decision).

## References
- Meeting notes: A6, Q4
```

---

## Issue #7 — A2 · Provision shared infra & deploy ClickHouse (ClickStack)
- **Labels:** `priority:high`, `infrastructure`, `clickhouse`
- **Assignees:** none *(owner Adilson — GitHub username unknown)*
- **Owner (notes):** Adilson
- **Blocked by:** none · **Blocks:** #8

**Body:**
```markdown
## Context
Sentinel stores observability data in ClickHouse. The team needs a shared, reproducible
environment (no shared infra deployed yet).

## Goal
Provision the shared testing environment and deploy ClickHouse.

## Acceptance Criteria
- [ ] Dockerfile / docker-compose to spin up ClickHouse locally.
- [ ] Shared cloud VM (8 GB RAM) running the stack, reachable by all members.
- [ ] Connection details documented in the KB (#10).
- [ ] A RAW landing table for incoming OpenTelemetry data exists.

## References
- Meeting notes: A2, D3, D4, D5, Q5 (deadline to be confirmed)
```

---

## Issue #8 — A3 · ClickHouse integration & team ramp-up
- **Labels:** `priority:high`, `clickhouse`
- **Assignees:** `victoru2` *(co-owner Alex Botelho — username unknown)*
- **Owner (notes):** Victor Urquiola + Alex Botelho
- **Blocked by:** #7

**Body:**
```markdown
## Context
With ClickHouse deployed (#7), integrate it with the generator/OTel pipeline and ramp the
team up on ClickHouse.

## Goal
Validate end-to-end ingestion into ClickHouse and build team competency.

## Acceptance Criteria
- [ ] OpenTelemetry data successfully written to and queried from ClickHouse.
- [ ] Ingestion/query examples documented in the KB (#10).
- [ ] Self-study notes shared with the team.

## Dependencies
- Blocked by #7 (ClickHouse must be deployed).

## References
- Meeting notes: A3
```

---

## Issue #9 — A1 · Build Go OpenTelemetry data generator (logs/metrics/traces)
- **Labels:** `priority:high`, `data-generation`, `go`
- **Assignees:** `viniap` *(co-owner Caio Reis — username unknown; Caio is volunteer lead)*
- **Owner (notes):** Caio Reis + Vinícius Peres
- **Blocked by:** #4 (scope)

**Body:**
```markdown
## Context
First of three planned generator implementations (Go first; Python and Rust later).
Go selected for its more mature OpenTelemetry support. Basic local OTel integration and
Azure Monitor log-format research already done.

## Goal
Build a Go data generator producing OpenTelemetry logs, metrics, and traces, writing into
the ClickHouse RAW table.

## Acceptance Criteria
- [ ] CLI generates valid OTel logs, metrics, and traces.
- [ ] Output conforms to the scope defined in #4.
- [ ] Writes to ClickHouse (#7) RAW table.
- [ ] README with usage; code in the shared repo.
- [ ] Demoed in the Luan session (#11).

## Dependencies
- Blocked by #4 (platform scope) — generator targets depend on it.
- Relies on #7 (ClickHouse) for output sink.

## References
- Meeting notes: A1, D1, D2
```

---

## Issue #10 — A4 · Create documentation & KB structure in repo
- **Labels:** `priority:medium`, `documentation`
- **Assignees:** none *(owner: all members)*
- **Owner (notes):** All members
- **Blocked by:** #6 (soft — conventions)

**Body:**
```markdown
## Context
Centralize documentation and AI-generated insights in the shared GitHub repo. Mixed
experience levels make knowledge sharing as important as delivery at this stage.

## Goal
Create the knowledge base (KB) structure and seed it with current decisions and setup docs.

## Acceptance Criteria
- [ ] KB directory structure created in the repo.
- [ ] Architecture overview (generators → OTel → ClickHouse) documented.
- [ ] Scope decision (#4), infra/connection docs (#7), and conventions (#6) captured.
- [ ] Contribution guidelines for the KB.

## References
- Meeting notes: A4, D10
```

---

## Issue #11 — A5 · Present progress & architecture plan to Luan
- **Labels:** `priority:high`, `milestone`
- **Assignees:** `viniap` *(owner: all members)*
- **Owner (notes):** All members
- **Blocked by:** #4, #7, #9

**Body:**
```markdown
## Context
Milestone checkpoint with Luan (originally the next day after Sync 02). Aggregates the
week's progress and the proposed architecture.

## Goal
Present current progress and the architecture plan (generators → OpenTelemetry → ClickHouse)
to Luan and capture feedback/actionables.

## Acceptance Criteria
- [ ] Scope (#4) presented and validated.
- [ ] Infra status (#7) and Go generator demo (#9) shown.
- [ ] Feedback captured and turned into follow-up issues.
- [ ] Meeting summary recorded (per the team's post-Luan summary practice).

## Dependencies
- Blocked by #4 (scope), #7 (infra), #9 (generator demo).

## References
- Meeting notes: A5, D9
```

---

## Issue #12 — A9 · Study agent orchestration framework (CrewAI / LangGraph / Agno)
- **Labels:** `priority:medium`, `research`, `agents`
- **Assignees:** none
- **Owner (notes):** TBD
- **Blocked by:** #4 (soft — scope informs framework needs)

> **Provenance note:** Agent orchestration frameworks were **not explicitly assigned** in
> "Brainstorming - Sync 02" (May 25) — the topic only surfaced indirectly there
> (*"we're not coding yet, does it make sense to use this?"*). The substantive discussion —
> the deferred **CrewAI vs LangGraph vs Agno** decision — is from the **May 19 Weekly Sync**.
> This issue is added as a forward-looking follow-up that ties both meetings together.

**Body:**
```markdown
## Context
Sentinel's agent layers (detector → diagnoser → healer → auditor) will need an orchestration
framework to manage agent sequencing, tool calls, and inter-agent messaging. In the May 19
Weekly Sync the choice between CrewAI, LangGraph, and Agno was raised and explicitly deferred
to a dedicated decision meeting. In Sync 02 it surfaced only indirectly (the team is not in a
full coding phase yet). This spike de-risks that future decision.

## Goal
Evaluate CrewAI, LangGraph, and Agno and produce a recommendation for Sentinel's agent layer.

## Acceptance Criteria
- [ ] Comparison of CrewAI vs LangGraph vs Agno across: maturity, multi-agent orchestration,
      tool/MCP support, ClickHouse/OTel integration, Python support, self-hosting/licensing.
- [ ] Note native ClickHouse integration / adapters for each (relevant to the recall layer).
- [ ] A small spike: one detector-style agent reading sample OTel and returning insights,
      built in the leading candidate.
- [ ] Written recommendation + trade-offs, recorded in the KB (#10).
- [ ] Findings shared ahead of the dedicated framework-decision meeting.

## Dependencies
- Soft-blocked by #4 (platform scope informs which agent behaviors matter).
- Output feeds the future detector/diagnoser/healer/auditor implementation issues (not yet created).

## References
- Brainstorming - Sync 02 (May 25, 2026) — indirect mention only.
- Weekly Sync Up | Crew B: Sentinel (May 19, 2026) — CrewAI vs LangGraph vs Agno, decision deferred.
- meetings/notes/2026-05-19-weekly-sync-crew-b-sentinel.md (Open Question Q1)
```

---

## To create these for real

Re-run the command and pick **"All 9"** or a subset, and I'll:
1. Create them in the order above so `blocked by #N` references resolve to real numbers.
2. Auto-create the label set (`priority:*`, `scope`, `infrastructure`, `clickhouse`, `data-generation`, `go`, `documentation`, `process`, `milestone`, `blocker`, `research`, `agents`).
3. Assign `viniap`/`victoru2` where they're owners; leave others unassigned with owners named in the body.
4. Optionally link parent/child via GitHub sub-issues instead of plain `blocked by` text — say the word.

**Note:** GitHub has no native "blocked by" field; dependencies are expressed as text references (`#N`) or sub-issue links. Confirm which you prefer before creation.
