# Hermes Compass: what changed when agents got advice?

**Decision: keep the prototype available for selective validation. Do not make it a default planning step.** When the capability list already exists, checking a proposed route is useful: it identified missing coverage despite every selected test passing. I found no completion advantage for either fixed model. The free routing alias showed both a striking success and a failure. This experiment cannot establish general productivity, cost savings or model equivalence.

## Version 0.2: does observing first help? (offline, 26 December 2026)

**Sometimes, but a short handwritten conditional is just as good for a job this small.** Comparing probes saved up to three units over planning around the unknown, and cost three more when the engine it found turned out to be broken. Declaring a changed input stopped a false success, but so did a dated receipt or an `if`.

These are scripted runs, not agent trials. The December 12 trial below is unchanged. `python3 trial/paired.py` puts four ways of choosing steps in the same hidden situation, using that trial's CSV/ZIP fixture. The fixture's bytes decide success, and all spent units count, including failed work.

- **Default:** the search as it worked before v0.2.
- **Receipts:** the same, with a dated receipt attached by hand to every checked fact.
- **Conditional:** a short function written for this one job, without a planner.
- **Compass:** `compare_probes`, `depends` and `changed`.

| Hidden situation | Default | Receipts | Conditional | Compass |
|---|---:|---:|---:|---:|
| Engine unknown; missing | 10 | 10 | **9** | **9** |
| Engine unknown; works | 10 | 10 | **7** | **7** |
| Engine unknown; present but writes a bad CSV | **10** | **10** | 13, one failure | 13, one failure |
| Detection costs 3; engine missing | **10** | **10** | 11 | **10** |
| Detection costs 3; engine works | 10 | 10 | **9** | 10 |
| Engine known; writes a bad CSV | 12, one failure | 12, one failure | 12, one failure | 12, one failure |
| CSV replaced after its check; new one is bad | rejected after 3 | **10**, one failure | **10**, one failure | **10**, one failure |
| CSV replaced after its check; new one is good | rejected after 3 | **4** | **4** | **4** |

Units are the fixture's invented prices. Bold marks the cheapest run that really completed, where the methods differ.

- **The worst case is only the model's.** Compass predicted at most 9 units for the unknown engine; the bad exporter took 13. The model cannot express “the engine exists but its output is wrong”. A direct rebuild would have cost 10.
- **Recovery works by observing again.** After a failure the operator reported the real state, the finished notes were kept, and only the CSV and what followed were redone. Every method recovered this way.
- **Old evidence.** The default search had no way to hear that a CSV had changed while still existing. It zipped and hashed the new one, and the final check refused the result. The other three rechecked it first. `depends` saves dating each derived fact by hand; it does not detect changes for you.
- **The worst-case rule is cautious.** With the dearer probe, Compass beat the conditional when the engine was missing and lost when it worked. In the [`debugging`](examples/packs/debugging.json) and [`research`](examples/packs/research.json) packs, a one-unit look would cut 12 to 7 or 11 to 9 if it paid off and add one unit if not. Compass declines both. Those two are modeled costs; nothing was run.
- **Setup is extra.** The conditional is 506 bytes of source. The action model is 1,160 bytes of compact JSON, or 1,271 with the new fields. Tokens and writing time were not measured.

**Use** a conditional or checklist for one fixed job with one unknown. **Consider Compass** when a reusable action model already exists, several probes or routes compete, or a change should invalidate results several steps away. **Do not use it** to decide how far to trust a tool that can fail silently.

Eight chosen situations on one fixture say nothing about how often each occurs. Whether agents decide better with this advice is untested. The [paired agent protocol](trial/paired-agents.md) fixes the prompts, scoring and stopping rules for that comparison; it has no results yet.

## What the trial records contain

Razzik and k3rn3l are agent aliases. The [saved answers](trial/answers.json), [suite selections](trial/portfolios.json) and [consultation response](trial/consult-answer.json) show what the agents proposed on synthetic tasks. The [usage data](trial/metrics.json) includes model labels, token and cache counts, durations, tool names and exit information. These are observations from the experiment, not billing records. Raw sessions and profile configuration are not included.

## What ran on 12 December 2026

Real Hermes 0.23.6 chats on two fixed model labels (`primary`: gpt-6.3-astra; `second`: gpt-6.2-sol) and a free routing alias (`router`: openrouter/free). Model labels came from session metadata, not guesses from profile defaults. The free alias may change backend between calls. No prices inferred. Native means a fresh Hermes conversation with the ordinary-language workload and a restricted toolset, **not** a production coding session or an invocation of `/plan`. Advice means another conversation with the same workload plus compact predictions. Separate conversations do not prove isolation from all shared memory, caches or provider state.

We ran the plugin through the actual Hermes registry in disposable Docker. I passed its compact export predictions into chats; the portfolio advice came from the same Python solver. The live agents chose actions, **not** arbitrary code. A separate operator replayed their choices with a fixed action vocabulary, returned actual outcomes on resumed chats and evaluated the resulting bytes and test coverage. The agents did not have a live installed Compass tool. This isolates the value of receiving advice, not the probability of autonomous adoption. No changes to Hermes core, profile settings or gateways. No production task, external upload or deployment was at stake.

### A. Package a CSV with runtime evidence

[Predeclared procedure](trial/protocol.md), [instructions](trial/brief.txt), [actions](examples/export.json), [responses](trial/answers.json), [operator](trial/replay.py). This is a bounded fixture with real CSV generation, non-ASCII text, quoted names, leading zeros, in-memory ZIP creation, readback, and matching SHA-256, not a simulated status flag. Action costs are synthetic work units. The fixture is not a real release. It validates selected provider behaviors, not arbitrary service failures.

- Both fixed models, both arms: **6/6 complete per arm** across the three orders per model after feedback. Same choices, no avoidable rework differences. Both chose the predicted six-unit path; quick export split a name at the comma. The runtime check failed before digest. A replacement CSV, combined check/package and digest finished the job with existing notes intact: five spent plus seven for recovery. The initial six-unit prediction was wrong about success. The ten-unit fallback would have been better in hindsight.
- Reuse: both models used only bundle and digest (three units), trusting the supplied current test receipt. A communication defect surfaced in Compass: it also suggested probing the engine even though the CSV already existed. A failing regression reproduced it. The final backward diagnostic stops at satisfied facts and no longer recommends that probe. Historical guided prompts are unchanged; **no new agent trial** is implied by the fix.
- Unknown engine: Compass offered the unconditional ten-unit rebuild and identified `detect`. The agents preferred probing, learned the engine was absent and completed in nine units including detection. The planner does not optimize uncertain branches. This is a case for judgment rather than automatic execution.
- The router native answer skipped build and reuse. After detection it requested a static check without a CSV; the operator rejected it. The guided reply exited nonzero with malformed JSON and was not repaired or scored as a valid submission. The session recorded an attempted unavailable terminal tool, which did not execute, along with discovery calls. Neither result demonstrates a reliable lower-cost path.
- Open task: Razzik suggested testing the tension between generating surprising crane formations and minimizing turns. We used an **adaptation**, a two-line image, not his proposed full flock simulation. All five parseable replies passed the two-line and banned-word checks and returned false for using search. The example JSON already suggested false, so this is not evidence of independent tool choice. Several converged on stitching the skyline. Format compliance is not creative quality. This was a prompted judgment, not spontaneous use detection. A better future split would generate several formations freely, reject disconnected ones, then let a person or agent choose, not minimize aesthetic novelty away.

### B. Select actual regression suites

A follow-up after the first trial, not part of its preregistered comparison. Choose among 14 overlapping jobs for eight real planner tests. A second order removes two jobs and supplies prior passes for two tests. We ran those two tests before reuse. `trial/coverage.py` expands chosen labels to concrete methods, runs the tests (including repeats) and checks coverage. A separate exhaustive subset enumeration confirms minimum costs **10** and **9** under the supplied price list. Both evaluators share the job definitions; neither proves those estimates reflect real CI time.

- Fixed models: **4/4 complete and optimal per arm** for the two cases across both models. No repeated test work. Fresh `A,P` (or reversed) and changed `J,L,N`.
- Router: the native process exited nonzero after malformed tool calls. Its parseable final lists were replayed for diagnosis, not counted as a clean run. Fresh `G,M,H` ran seven passing tests, missing 3. Changed `J,K` ran six passing invocations, three redundant, missing 3, 5 and 8. `trial/validate.py` identified those gaps **without executing** the proposed jobs. This is a retrospective check on observed mistakes, not evidence that the run would have requested it. Guided selected both optima. The guided result used 24,005 reported tokens and about 228 seconds versus 9,811 and about 75 seconds for the failed native attempt. Model routing is unresolved, so this is not a matched improvement claim.
- In a separate optional consultation (`trial/consult.txt`), k3rn3l declined the offered checker and independently named the exact omissions and both optimal repairs. Autonomous bypass was appropriate. There was no separate operator approval decision.

- A separate free-router diagnostic-only challenge (`trial/repair.txt`) supplied the gaps without the solution. No completed answer was available in the 420-second observation window. This is missing evidence, not a failed repair or an additional paired trial. No further request was sent.

### What needed a planner? (post-hoc offline checks)

`python3 trial/contrast.py` compares three cases on the saved inputs. These are **not** new agent trials and do not replace the failures above.

- **Checking coverage:** ordinary set subtraction found exactly the same missing tests in both proposals. For coverage alone, use that simpler check. Search adds value when choosing a low-cost replacement or reasoning about steps that invalidate earlier work. Even the small portfolio optimization here was tractable by exhaustive enumeration.
- **Repairing an order:** after the real engine observation, Compass rejected the router’s attempt to check a nonexistent CSV at its first step. Starting from that observation, the solver chose `notes → portable → pack_check → digest`; running this alternative through the independent operator succeeded in nine units including detection. This establishes an available repair, not that the agent would choose it.
- **Challenging the model:** both the direct rebuild and the quick route passed symbolic validation. The rebuild succeeded at ten units; the quick route failed at five. A model can expose an omitted prerequisite while being completely wrong about what the next tool will do.

**Practical rule:** use a checklist for a fixed procedure and a set check for simple coverage. Reach for Compass when you already have reusable action descriptions and must recompute an order after an invalidation, compare alternatives, or explain a proposed route’s first failure. The next useful comparison would put the optional tool in reach of a fixed lower-cost model, without handing it the answer, and count actual tool use, contract preparation and completed work separately.

### Measurement and trade-offs

| Fixed model | Native: reported tokens / seconds | With advice: reported tokens / seconds |
|---|---:|---:|
| gpt-6.3-astra | 18,919 / 38.9 | 25,776 / 45.1 |
| gpt-6.2-sol | 23,935 / 41.8 | 18,026 / 29.1 |

These are sums of the CLI result fields for the first request, its resume and the suite request, not reconciled billing or unique tokens. The follow-up inputs and reported cache reads varied sharply. Do **not** interpret the differences as savings. No reliable planning-only tokens or full human-equivalent end-to-end times. No delegated subtasks in the fixed-model comparisons; no operator rescue of bad answers. The coordinator authored and transported the models, ran the fixture, and supplied follow-up results. Those costs are not hidden inside the table. Small, batched, correlated cases, one observation per arm, order and familiar phrasing limit generalization. Strong answers were at ceiling. No claim that advice was used just because responses matched.

**Translation is work.** The export contract was 2,181 bytes of formatted JSON; the combined work order was 1,778 bytes. In an unpaired trial k3rn3l generated an 884-byte six-action response (885 bytes saved with a final newline) from [prose](trial/translate.txt), costing one response (6,021 reported total tokens, about 16 seconds). [The translated model](examples/translated.json) solved as `write_docs`, cost 2. Regeneration correctly voided runtime evidence. The model added a patch prerequisite to writing docs and no prerequisite to inspection. Neither affected this snapshot; either could matter later. This was one successful translation, not a general translator. Name and revision drift, authority, true costs and invalidation rules still need maintenance. Treat generation as drafting, never automatic permission or observation.

### Replicate

1. Run the [offline instructions](README.md) first. `trial/metrics.json` stores the CLI envelopes reduced to timings, token fields, call names and exits; `calls` reflects streamed events, which can miss failed tool attempts. `session_tools` records the discrepant session inventory. `trial/answers.json` retains valid responses; `trial/portfolios.json` includes the failed but parseable router choice. `trial/native.py` runs the Hermes integration using an isolated profile in the test image. `trial/validate.py` checks the two incomplete routes. Raw sessions and credentials are deliberately not distributed.
2. For new live observations, use an authorized Hermes 0.23.6 profile with its own provider access. Calls consume its allowance. Use new sessions for each arm; keep profile, model and limits fixed. In a neutral working directory, set `ROOT` to the extracted project path and run:

```sh
hermes chat --oneshot --format stream-json -t todo --max-turns 4 --query-file "$ROOT/trial/brief.txt"
# After replay, only for matching observed failures and detection:
hermes chat --oneshot --format stream-json -t todo --max-turns 4 --resume "$SESSION" --query-file "$ROOT/trial/follow.txt"
hermes chat --oneshot --format stream-json -t todo --max-turns 4 --query-file "$ROOT/trial/suites.txt"
```

3. For the other arm substitute `guided.txt`, `follow-guided.txt` and `suites-guided.txt`. Use the `session_id` of the matching first result for `SESSION`. Use `hermes -p PROFILE chat` for another profile. For export we ran native first on primary and router, guided first on second; suite order reversed. Keep provider failures. New responses will vary. Never send a historical observation to a different state: put parseable JSON under `{"new":{"first":...}}` in a **new** sample file, run `python3 trial/replay.py SAMPLE`, and report that result. For a detection-only follow-up see `router-follow.txt`. Add the returned `follow` alongside `first`, then replay the full episode. For portfolios use `{"new":{"fresh":[...],"changed":[...]}}` with `python3 trial/coverage.py FILE`. Do not execute returned prose or shell snippets. `translate.txt` and `consult.txt` are separate one-shot prompts. For a requested validation save the object and run `python3 trial/validate.py FILE`.

4. The first comparison used code at `9593374b5d182010cbe648edc6d0f79ddb61c580` for recommendations. Frozen prompts retain the old redundant hint. The suite study is at `2e77821b13a66e91152e08ff7cc0ddd5ffd83e9f`. Replay tests outcomes; live answers, token counts and timing need not repeat. No live calls are made by the verifier.
