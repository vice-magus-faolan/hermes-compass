# Why a small advisory tool? | 12 December 2026

**Use symbolic planning when a wrong sequence is cheap to describe and costly to execute.** Keep Hermes responsible for interpreting the job. Prefer validating a concrete proposal before searching for one. See [the trial](FINDINGS.md) for what actually happened.

## What is already in Hermes

Installed: `hermes --version` returned **v0.23.6**, clean detached `a6d60eda2aa6d0bf59189a79647ca8e35600a141`. Upstream `main` observed via Git remote HEAD and repository API at `386e0a799abc1f174f196ea89913ddf144875091`. A subsequent Git HEAD check returned `1eeaf656749b843caac22ab66e36b30e08dd4627`. The six-commit comparison did not change the specific upstream source paths cited below.[72] This is a dated, selective source comparison, not an inventory of every plugin or a runtime test of upstream HEAD.

- The conversation loop already alternates between tool rounds and text responses.[43][44]
- `/plan` produces a Markdown plan without doing the work.[45][50]
- `todo_list` maintains a revisioned session list. A simple “what next?” question often needs nothing new.[29][71]
- Persistent goals use a judge and continuation, with optional executable gates. A real command can check completion today without Compass. The upstream goal manager moved into a package; it still has gates and a judge. Those checks are not search over alternate tools.[25][31]
- Kanban can ask an auxiliary model to decompose a triage request, then create and link the graph.[24][70]
- Native delegation launches specialists. Do not turn a draft route into assignments or substitute model success for a worker result.[27][34]
- Skills support discovery and selective loading. Keep the procedure in its skill. If a recurrent action merits a contract, put one reviewed, versioned example next to that skill and let the agent load it on demand. No global scraping or parallel registry.[26][33]
- Plugin contexts expose tool and hook registration in both revisions. The test uses just one tool, no hooks. The adapter does not intercept the reasoning loop or require a memory provider.[28][32]

Local discovery included `hermes plugins list`, `hermes mcp list`, available skills, and searches of the installed core, catalog and skill trees for GOAP/PDDL/symbolic planning. The configured default MCP list showed Hindsight. Relevant catalog entries are different products: calendar constraint scheduling, approval-oriented plan mode, and decomposition into units and waves.[35][36][37]

The synthetic manufacturing example is a useful domain-specific comparison, not evidence of general capability search.[38] This is bounded discovery, not proof no alternative exists.

For a stable procedure I would start with a skill and a checklist. The third-party Planning with Files guide for Hermes describes turn-by-turn plan injection and progress reminders: useful continuity, not least-cost search.[55]

## Approaches compared

- **STRIPS / GOAP.** Use state changes, preconditions and effects as the portable insight. Orkin’s F.E.A.R. account illustrates costed actions, invalidated paths and replanning. Our implementation is forward uniform-cost search, not a port of that game’s planner. Grounding, discrete state and reliable observation are the expensive parts here.[9]
- **PDDL** is a representation, not an engine. It separates reusable domains from problems. Worth adopting if multiple tools must exchange rich typed domains. Compiling each unknown to a positive/negative pair, maintaining mutual exclusion and decoding external diagnostics would add complexity here.[51]
- **HTN** decomposes tasks by methods; useful for known procedures, less attractive when discovering unexpected combinations matters. Keep those methods in skills until repeated domains justify refining abstract actions.[66]
- **BDI** separates beliefs, desires and intentions. Retain that distinction as a design analogy: observed snapshot, desired outcome, then an agent commitment. Do not introduce another interpreter or intention store. Jason is a concrete implementation with a belief base and plan library.[67][68]
- **Neuro-symbolic split.** LLM+P translates language into PDDL, solves, then translates back. The first translation can silently lose the objective. PlanBench motivates distinguishing reasoning about change from familiarity. We tested the translation and independently checked executed outputs rather than importing published success rates.[1][2]
- **Critique before generation.** LLM-Modulo argues for two-way interaction with external model-based verifiers. A generator can propose, an independent checker can identify a missing outcome, and the agent decides how to repair it. Our optional-consult test and post-hoc validation are small probes of that idea, not a replication.[73]
- **Incomplete information and online planning.** Planning under partial observability can search over beliefs and possible observations.[54] This tool instead replans from a single supplied snapshot; it does not produce a contingent policy. Since v0.2 the opt-in `compare_probes` inspects both outcomes of one available observation and compares the worse one with the direct route. Stop for an observation when useful, invalidate only affected evidence and solve again. Without calibrated likelihoods, do not assign made-up expected values. If different observations have radically different consequences, inspect both branches or use a contingent planner. The prototype does not find multi-step sensing strategies.

## Reuse decision

Pyperplan is small, but its documented STRIPS subset lacks action costs.[4] Fast Downward is the serious option for bigger classical domains with nonnegative integer costs.[8] For this prototype, a direct search over small maps avoids PDDL compilation and a solver process.

Unified Planning provides engine-independent modeling, validation and replanning; prefer it over growing a new solver ecosystem if these requirements arrive.[3][64]

Two real MCP alternatives: PDDL MCP Server describes domain matching, generation, Fast Downward and validation. Planning Copilot documents separate solving, validation and simulation components. They are plausible for an existing PDDL estate, but more operational surface than a pure in-process snapshot here. These are documentation comparisons, not installed, licensed-for-redistribution or performance claims. No third-party planner code was incorporated.[15][39]

## Integration judgment

- An optional Waypoint reference could supply a revision-bound observation. A corrected citation need not invalidate the experiment it cites. Conversely, an old test pass cannot certify a new artifact. Preserve provenance at the producer, not in a second database.
- Temper could inform estimates only with comparable task outcomes and enough attempts. A tool returning successfully is not a successful objective. Hindsight can suggest candidate actions or previous failure modes, never current permission or proof.
- Native Kanban remains the place to validate ownership, real dependencies, authorization and review. An agent may reject the suggested order or solve outside the vocabulary. A retrospective can inspect a missed action, wrongly hard prerequisite, or needless probe using one failed example. No new scheduled process.
- Maintenance belongs with the capability owner: keep prerequisites, invalidations, costs and one discriminating regression together. Retire the contract if its upkeep exceeds saved rework. Avoid automatic rollout, learned numeric prices, mandatory review, or a core loop edit on this evidence.

Sources below identify the inspected upstream paths, versions or mutable project documentation. Published claims about an extension are not integration tests.

## Sources

[1] https://arxiv.org/abs/2304.11477
[2] https://arxiv.org/abs/2206.10498
[3] https://github.com/aiplan4eu/unified-planning
[4] https://github.com/aibasel/pyperplan
[8] https://www.fast-downward.org/latest/documentation/pddl-support
[9] https://www.gamedevs.org/uploads/three-states-plan-ai-of-fear.pdf
[15] https://github.com/NBNBTM/pddl-mcp-server
[24] https://github.com/NousResearch/hermes-agent/blob/a6d60eda2aa6d0bf59189a79647ca8e35600a141/hermes_cli/kanban_decompose.py
[25] https://github.com/NousResearch/hermes-agent/blob/a6d60eda2aa6d0bf59189a79647ca8e35600a141/hermes_cli/goals.py
[26] https://github.com/NousResearch/hermes-agent/blob/a6d60eda2aa6d0bf59189a79647ca8e35600a141/tools/skills_tool.py
[27] https://github.com/NousResearch/hermes-agent/blob/a6d60eda2aa6d0bf59189a79647ca8e35600a141/tools/delegate_task_tool.py
[28] https://github.com/NousResearch/hermes-agent/blob/a6d60eda2aa6d0bf59189a79647ca8e35600a141/hermes_cli/plugins_context.py
[29] https://github.com/NousResearch/hermes-agent/blob/a6d60eda2aa6d0bf59189a79647ca8e35600a141/tools/todo_tool.py
[31] https://github.com/NousResearch/hermes-agent/blob/386e0a799abc1f174f196ea89913ddf144875091/hermes_cli/goals/manager.py
[32] https://github.com/NousResearch/hermes-agent/blob/386e0a799abc1f174f196ea89913ddf144875091/hermes_cli/plugins_context.py
[33] https://github.com/NousResearch/hermes-agent/blob/386e0a799abc1f174f196ea89913ddf144875091/tools/skills_tool.py
[34] https://github.com/NousResearch/hermes-agent/blob/386e0a799abc1f174f196ea89913ddf144875091/tools/delegate_task_tool.py
[35] https://github.com/NousResearch/hermes-agent/blob/a6d60eda2aa6d0bf59189a79647ca8e35600a141/plugin-catalog/solverforge-planner.yaml
[36] https://github.com/NousResearch/hermes-agent/blob/a6d60eda2aa6d0bf59189a79647ca8e35600a141/plugin-catalog/plan-mode.yaml
[37] https://github.com/NousResearch/hermes-agent/blob/a6d60eda2aa6d0bf59189a79647ca8e35600a141/plugin-catalog/aunx-decompose.yaml
[38] https://github.com/NousResearch/hermes-agent/blob/a6d60eda2aa6d0bf59189a79647ca8e35600a141/plugin-catalog/agentic-operations.yaml
[39] https://github.com/SPL-BGU/PlanningCopilot
[43] https://github.com/NousResearch/hermes-agent/blob/a6d60eda2aa6d0bf59189a79647ca8e35600a141/agent/conversation_loop.py
[44] https://github.com/NousResearch/hermes-agent/blob/386e0a799abc1f174f196ea89913ddf144875091/agent/conversation_loop.py
[45] https://github.com/NousResearch/hermes-agent/blob/a6d60eda2aa6d0bf59189a79647ca8e35600a141/hermes_cli/cli_commands_mixin.py
[50] https://github.com/NousResearch/hermes-agent/blob/386e0a799abc1f174f196ea89913ddf144875091/hermes_cli/commands.py
[51] https://ipc08.icaps-conference.org/deterministic/data/mcdermott-et-al-tr-1998.pdf
[54] https://ijcai.org/proceedings/2011/324
[55] https://github.com/OthmanAdi/planning-with-files/blob/master/docs/hermes.md
[64] https://github.com/aiplan4eu/unified-planning/blob/master/docs/operation_modes.rst
[66] https://www.cs.umd.edu/projects/shop/description.html
[67] https://jason-lang.github.io
[68] https://jason-lang.github.io/api/jason/asSemantics/Agent.html
[70] https://github.com/NousResearch/hermes-agent/blob/386e0a799abc1f174f196ea89913ddf144875091/hermes_cli/kanban_decompose.py
[71] https://github.com/NousResearch/hermes-agent/blob/386e0a799abc1f174f196ea89913ddf144875091/tools/todo_tool.py
[72] https://github.com/NousResearch/hermes-agent/compare/386e0a799abc1f174f196ea89913ddf144875091...1eeaf656749b843caac22ab66e36b30e08dd4627
[73] https://arxiv.org/abs/2402.01817
