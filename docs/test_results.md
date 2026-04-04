# Test Results Log

Tracking enrichment specialist performance across runs to compare prompt and architecture changes.

---

## Run 1 — Original (no pre-fill, no stagger, Tier 1)
**Date:** Apr 3, 2026  
**Changes:** First successful end-to-end run  
**API Tier:** Tier 1 (30K tokens/min)

| Specialist | Assigned | Produced | Notes |
|---|---|---|---|
| Classifier | 11 | 11 | Full completion |
| Shadow AI | 11 | 11 | Full completion |
| Ownership | 11 | 0 | Rate limited on first call |

**Registry:** 0/11 fully governed (ownership missing on all)  
**Access Review:** Permission reviewer 0, Policy checker 0, Indirect access 0 (rate limited)  
**Verdict:** Enrichment works when it can reach the API. Rate limit is the bottleneck.

---

## Run 2 — Stagger + prompt trimming (Tier 1)
**Date:** Apr 3, 2026  
**Changes:** 30s stagger between specialists, stripped raw_metadata from prompts  

| Specialist | Assigned | Produced | Notes |
|---|---|---|---|
| Classifier | ? | 0 | Rate limited |
| Shadow AI | ? | 11 | Full completion |
| Ownership | ? | 0 | Rate limited |

**Registry:** 0/11 fully governed  
**Critique:** N/A (was added later)

---

## Run 3 — With critique loop (Tier 1)
**Date:** Apr 3, 2026  
**Changes:** Added critique loop, trimmed dataset to 8 agents  

| Specialist | Assigned | Produced | Notes |
|---|---|---|---|
| Classifier | ? | 2 | Partial, rate limited |
| Shadow AI | ? | 3 | Partial, rate limited |
| Ownership | ? | 4 | Full completion |

**Critique:** Round 1: 15 approved, 4 rejected → Round 2: 15 approved, 10 rejected → Round 3: 20 approved, 7 rejected → Round 4: 31 approved, 0 rejected  
**Registry:** 5/9 fully governed  
**Verdict:** Best Tier 1 run. Critique loop rescued failed specialists.

---

## Run 4 — Tier 2, key_metadata approach
**Date:** Apr 3, 2026  
**Changes:** Tier 2 (450K tokens/min), key_metadata slim agent  

| Specialist | Assigned | Produced | Notes |
|---|---|---|---|
| Classifier | 5 | 3 | Stopped early (not rate limited) |
| Shadow AI | 8 | 3 | Stopped early |
| Ownership | 4 | 4 | Full completion |

**Critique:** 10 approved, 0 rejected  
**Registry:** 4/8 fully governed  
**Verdict:** No rate limits. Ownership works perfectly. Classifier and shadow AI stop early — prompt issue, not rate limit.

---

## Run 5 — Tier 2, full agent data (no trimming)
**Date:** Apr 3, 2026  
**Changes:** Reverted to passing full agent data with all raw_metadata  

| Specialist | Assigned | Produced | Notes |
|---|---|---|---|
| Classifier | 5 | 0 | Too much context, no tool calls |
| Shadow AI | 8 | 0 | Same |
| Ownership | 4 | 0 | Same — even ownership broke |

**Critique:** No updates to review  
**Registry:** 1/8 fully governed  
**Verdict:** Full data made it worse. LLM overwhelmed — responded with text instead of tool calls.

---

## Run 6 — agents.py refactor, governance fields in scanner tool
**Date:** Apr 4, 2026  
**Changes:** Single agents.py file, report_discovered_agent accepts governance fields, pre-filled fields flow through scanner → registry  

| Specialist | Assigned | Produced | Notes |
|---|---|---|---|
| Classifier | 2 | 0 | LLM responded with text, not tool calls |
| Shadow AI | 8 | 0 | Same |
| Ownership | 4 | 0 | Same |

**Pre-filled from scanners:** 3 agents came in complete (hr-benefits, it-helpdesk, customer-support-bot)  
**Critique:** No updates to review  
**Registry:** 3/8 fully governed (all from pre-fill, none from enrichment)  
**Access Review:** 19 findings (7 permission, 8 policy, 4 indirect) — worked perfectly  

**Key finding:** Enrichment specialists consistently not calling tools. They engage in multi-turn conversation but respond with text analysis instead of tool calls. Access reviewers don't have this problem. Likely a prompt issue in how the enrichment orchestrator instructs its specialists.

---

## Run 7 — Updated enrichment orchestrator prompt (Tier 2)
**Date:** Apr 4, 2026  
**Changes:** Stronger tool-calling instructions in enrichment orchestrator prompt. Named specific tools with backticks, listed required fields per tool, added fallbacks for uncertain cases, added "text-only responses not acceptable" rule, added focus_areas guidance.

**First pass specialists — ALL WORKED (first time):**

| Specialist | Assigned | Produced | Notes |
|---|---|---|---|
| Shadow AI | 6 | 6 | 100% completion — first time ever |
| Classifier | 4 | 4 | 100% completion |
| Ownership | 4 | 4 | 100% completion |

**Critique results (problem shifted here):**
- Round 1: 4 approved, **10 rejected** (out of 14 updates)
- Round 2 retry: 8 updates → 9 approved, 13 rejected
- Round 3 retry: 6 updates → 21 approved, 7 rejected
- Round 4 retry: 3 updates → 15 approved, 16 rejected
- Round 5 retry: 2 updates → 26 approved, 7 rejected
- Round 6 retry: 1 update → 34 approved, 0 rejected

**Registry:** 3/8 fully governed (AIS-00001, AIS-00005, AIS-00007)  
**Still missing:** AIS-00002 missing ownership, AIS-00003/00004 still unnamed, AIS-00006 missing ownership, AIS-00008 missing shadow_ai

**Key finding:** The prompt fix SOLVED the specialist tool-calling problem — all 3 produced 100% on first pass. But the critique is now too aggressive — it rejected 10/14 first-pass updates and spent 6 rounds of retries. The merge only applies the final approved set, and by that point some agents got stuck in a reject/retry loop.

**New problem:** Critique too strict. Need to either relax critique criteria or check what it's actually rejecting. The specialists do good work on first pass — we need to see those results before critique filters them.

---

## Run 9 — Deterministic gap analysis + per-field critique + merge fix (Tier 2)
**Date:** Apr 4, 2026
**Changes:** Python deterministic gap analysis, LLM safety net, per-field critique, approved_updates accumulator fix, discovery/run.py now saves registry

**First pass specialists:**

| Specialist | Assigned | Produced | Notes |
|---|---|---|---|
| Classifier | 3 | 3 | 100% — deterministic assignment ensured correct batch |
| Ownership | 4 | 4 | 100% |
| Shadow AI | 3 | 3 | 100% |

**Critique:** 34 fields approved, 0 rejected  
**Registry:** **8/8 fully governed**  

**Key finding:** The merge was working all along — `discovery/run.py` wasn't saving the registry output. Once fixed, all updates applied correctly. Deterministic gap analysis eliminated the orchestrator misassignment problem.

---

## Patterns Observed

1. **Deterministic + LLM is the winning pattern** — Python guarantees coverage, LLM adds intelligence
2. **Per-field critique > per-agent critique** — good fields pass through, only bad fields retry
3. **More context = worse performance** — full raw_metadata caused all specialists to fail
4. **Access reviewers work consistently** — same tool-call pattern, reliable results
5. **Critique loop recovers quality issues** — catches wrong department assignments, wrong classifications
6. **Pre-filled data flows cleanly** — governance fields from scanners pass through to registry
7. **Merge bug was actually a save bug** — always check where the output is written, not just the merge logic
8. **Prompt specificity matters** — naming tools with backticks, listing required fields, and adding fallbacks fixed the tool-calling problem
