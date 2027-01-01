# Cross-Domain Pattern Library

Use this guide in **Phases 2–5** to pick the instruction architecture that matches *why* agents actually fail in your domain—rather than forcing every skill into a linear software-ops checklist.

## 1. Form-to-Failure Matrix

Different task domains fail for different reasons. Match the **instruction form** to the **failure mode**:

| Failure Mode | Typical Domains | Winning Instruction Form | Example Pattern |
| --- | --- | --- | --- |
| **Discipline failure** (agent shortcuts, skips tests, ignores steps) | Engineering, TDD, Security, Release | **Iron Laws / hard gates** + **Rationalization Table** (`Excuse -> Rebuttal`) + **Red Flags** | "If a skill applies, you do not have a choice"; rebuttal table mapping agent excuses to mandatory actions |
| **Shape / Taste / Voice failure** (generic "AI slop", flat UI, robotic prose) | UI/UX Design, Copywriting, Video, Creative | **Anti-slop default list** + **Numeric dials (1–10)** + **Brief-wins override** + **Two-pass critique** | Name exact model defaults to avoid, translate adjectives to numbers (`<300ms`, density 1–10), plan → critique → build |
| **Omission failure** (forgets sections, edge cases, or epistemic caveats) | PM, Marketing, Legal, Scientific Review | **Structural REQUIRED output slots** + **`What I Couldn't Assess`** + **Pre-send checklist** | Strict output contract with item caps (3–5 kill assumptions) and mandatory uncertainty disclosure |
| **Knowledge / Taxonomy bloat** (hundreds of palettes, APIs, rules, or schemas) | Design Systems, Cloud/Infra, Science DBs | **Local RAG / BM25 CLI** (`scripts/search.py` over `data/*.csv`) or **Pinned SHA-256 Snapshot** | Query local CSV/JSON on demand instead of dumping 1,500 lines of prose into `SKILL.md` |
| **Format / Behavioral drift** (verbose intros, over-engineering, buried answers) | Productivity, Style Overlays, Minimalism | **Short-circuit priority ladder** + **Contrastive Bad/Good pairs** + **Escape Hatch** | 40–80 line overlay with explicit `"Never cut"` / `"When to break the rules"` override and exit phrase |

## 2. Taste, Anti-Slop & Creative Calibration

For subjective domains (UI/UX, frontend, copywriting, media/video, editorial design), vague adjectives like *"make it clean, modern, and polished"* produce identical generic output. Replace them with four concrete mechanics:

1. **Name exact model-default clusters to avoid.** List concrete tells (e.g., uniform rounded-card trios, tracked-out ALL-CAPS eyebrows, `"delve"` / `"tapestry"` / `"it's important to note"` prose fillers, generic `rgba(0,0,0,.1)` shadows) instead of saying *"avoid generic output."*
2. **Translate adjectives into numbers.** Define bounded dials or ceilings:
   - Design dials: `--variance` (1–10), `--motion` (1–10), `--density` (1–10).
   - Motion/media ceilings: UI transitions `< 300ms`, never `ease-in` for responsive UI, 90%/80% video safe-area boxes.
   - Copywriting/PM caps: `< 80` char line length, max 3–5 bullet items per section.
3. **Establish a Brief-Wins hierarchy.** Explicitly state that anti-slop rules are *defaults*, not laws—if the user's brief explicitly asks for a listed pattern, **the brief always wins**.
4. **Mandate a two-pass Plan → Critique → Build loop.** Require a compact pre-build spec (tokens, wireframe, shot list, or outline), a self-critique asking *"does this sound/look like a default template?"*, and—when visual output is produced—a rendered inspection step (browser screenshot, PDF page render, or image preview).

## 3. Anti-Rationalization & Escape-Hatch Patterns

### Rationalization Tables (for High-Discipline Workflows)
Agents reliably invent plausible excuses to skip slow steps. Pre-empt them with a compact table in `SKILL.md`:

| Agent Rationalization | Mandatory Rebuttal |
| --- | --- |
| *"This is a small/simple change, no need for verification."* | Small changes cause silent regressions. Run the verification check anyway. |
| *"I already know the CLI flags from memory."* | Flags drift across versions. Verify with `--help` or live docs first. |
| *"I'll write the tests / check the schema after I finish."* | Post-hoc checks miss baseline invariants. Verify before modifying state. |

### Escape Hatches (for Style Overlays & Minimalism Modes)
Over-rigid skills break on emergencies or edge cases. Every behavioral/overlay skill should include:
- **Explicit `"Never cut"` safety invariants** (trust-boundary validation, security, accessibility, data-loss checks).
- **Activation & deactivation triggers** (e.g., `"stays active until 'stop <mode>'"`).
- **`When to Break the Rules`** explaining the exact observable conditions where detail overrides brevity.

## 4. Shared Context & Multi-Skill Composition

As skill libraries grow beyond a single folder, three patterns prevent duplication and brittle cross-references:

1. **Config-Outside-Skill Indirection.** Keep `SKILL.md` identical across projects by reading a committed project context file before asking intake questions (e.g., `.agents/product-context.md`, `docs/agents/issue-tracker.md`, `DESIGN.md`, or `.obsidian/app.json`). If absent, offer to create it once.
2. **Atomic Skills + Orchestrator Workflows.** Keep individual skills narrow and reusable (40–150 lines for pure frameworks). Chain multi-step rituals (e.g., discovery → assumption mapping → experiment design) via a separate orchestrator skill or host command with a plain-language fallback for hosts without slash commands.
3. **Explicit Related-Skill Routing.** End domain skills with a brief `Related Skills` note clarifying boundaries (e.g., *"For A/B test sizing, use `ab-testing`; for full launch plans, use `marketing-plan`"*). Never use fragile `../other-skill/` relative links that break when skills are installed individually.

## 5. Local Data Retrieval & Pinned Snapshots

When a skill depends on large structured reference sets (50+ palettes, 100+ APIs, compliance rules, or style guidelines):

- **Local BM25 / CLI Search (`scripts/search.py` + `data/`):** Keep `SKILL.md` under 200 lines and instruct the agent to query local CSV/JSON files via a zero-dependency script. Include a **0-result fallback contract** (*"on 0 results, retry once with broader terms, then declare a fallback instead of inventing matches"*).
- **Offline Pinned Snapshots:** When auditing against an external standard (accessibility guidelines, security checklists), bundle a pinned snapshot in `references/` with its upstream source URL, commit SHA or date, and SHA-256 hash—and instruct the agent **not** to fetch unpinned live rules over the network during audits.
