# 08 — Roadmap

**Status:** LIVING (describes the system as it works today)

One flat, numbered list in build order: finished tasks are checked, the rest follow in the suggested order (small and independent first, those that gain from more data later, the ones needed late in a process last). Every task points to the spec that describes it and, where it matters, to what it depends on. Nothing here is a phase or a gate: each task is picked up, built, tested and documented on its own.

**Next up: task 23** (the first unchecked one).

1. [x] Project skeleton: config, SQLite with migrations, `doctor`, tests and lint
2. [x] Sources: Greenhouse, Lever, Ashby and five remote aggregators, dedupe, company discovery — [03](03-sources.md)
3. [x] Hard filter with `explain` and `refilter` — [04](04-filtering.md)
4. [x] LaTeX CV parser and markers, `cv check`, `cv init` — [06](06-tailoring.md)
5. [x] LLM scoring (subscription or API backend), batches, cache, selection, `calibrate` — [05](05-scoring.md)
6. [x] Tailored CV and cover letter (LaTeX → PDF) with verification, `cv translate`, `letter init`, `review` — [06](06-tailoring.md)
7. [x] Application tracking: stages, interviews, `mark`, `stats` — [02](02-data-model.md)
8. [x] Local web UI: Home, Matches, Applications, Documents, Actions, Settings — [09](09-web-ui.md)
9. [x] Settings editor in the UI (criteria, AI, sources, CV, letter, company list) with safe writes — [09](09-web-ui.md)
10. [x] Build a package by hand for any posting; delete generated documents — [09](09-web-ui.md)
11. [x] Favorites and company block list — [11](11-favorites-and-blocklist.md)
12. [x] Add a posting by hand (URL or pasted text), scored and packaged on its own — [10](10-manual-postings.md)
13. [x] Frontend redesign: Kinetic Horizon tokens, self-hosted font, mascot, restyled pages, optional dark theme — [18](18-frontend-redesign.md)
14. [x] Matches: *Posted* (freshness) filter and filters that apply as you choose — [23](23-job-matches-filters.md)
15. [x] Always five best matches: Top matches board, *Not for me* with suggestion-only reasons, one-click fill — [22](22-top-matches.md)
16. [x] Get on Board and Himalayas sources (keyless; verified live, 8 matches on the author's criteria) — [14 §7.1](14-new-sources-api-keys.md)
17. [x] The Muse as a new source (keyless, optional key, rate-limit aware) and credential redaction for keyed sources — [14](14-new-sources-api-keys.md)
18. [x] Open source ready: MIT license, CI, contribution files, source registry, `jobhunter init`/`demo`, Docker, user docs, `doctor` fix hints — [19](19-open-source-ready.md)
19. [x] Agent-ready repository: `CLAUDE.md` (commands, definition of done, code map), `AGENTS.md`, `specs/README.md` (index, statuses, template); specs 00-09 brought up to date
20. [x] Demo workspace (`scripts/seed_demo.py`) and README
21. [x] UI refinement "The Quiet Cockpit": one orange voice, flat surfaces, review workspace, accessibility floor, Home as a cockpit (audit 11/20 → 16/20) — [24](24-ui-refinement.md)
22. [x] Visual overhaul "Flight Deck": top bar, four-stage pipeline strip on every page, new palette and fonts, recomposed Home, posting page, Actions and Documents — [25](25-visual-overhaul.md)
23. [ ] **Eligibility and language gates, skill gaps, package checks (ATS, requirement coverage), submitted archive and follow-up drafts**, from a review of an external job-search framework — [26](26-eligibility-gaps-followups.md) · five slices; approved by the author, not started (documents only for now)
24. [ ] **Posting quality**: ghost-job, repost and scam signals; "is it still open?" check — [21](21-posting-quality.md)
25. [ ] **CV importer**: any CV to a marked LaTeX master — [16](16-cv-importer.md)
26. [ ] **First-run setup wizard** in the UI (uses the importer for its CV step) — [15](15-onboarding-wizard.md) · after the importer, or first with the "I have a marked CV / skip" paths
27. [ ] **Market insights**: skills demand, gaps vs your CV, what a single rule discards, pay — [13](13-market-insights.md) · gains from The Muse and some weeks of data
28. [ ] **Offer negotiation helper** — [17](17-offer-negotiation.md) · needs the pay percentiles of the insights task
29. [ ] **Interview preparation kit**, on demand once a company answers — [12](12-interview-prep.md)
30. [ ] **More keyless sources**, one task each: Landing.jobs, JustJoin.it, 4 Day Week, Jobspresso, CryptocurrencyJobs, Hacker News "Who is hiring?" — [14 §7](14-new-sources-api-keys.md)
31. [ ] **More company-board ATS**: Workable, Recruitee, SmartRecruiters, BambooHR, Breezy HR, Jobvite — [14 §7](14-new-sources-api-keys.md)
32. [ ] **Interview story bank** (reusable STAR+R stories traceable to the CV) — [12 §12](12-interview-prep.md) · after the interview kit
33. [ ] **Funnel patterns**: which sources and companies advance or ghost you — [13 §12](13-market-insights.md) · needs weeks of real data
34. [ ] **Adzuna and Jooble sources**, once there are keys — [14](14-new-sources-api-keys.md)
35. [ ] **OpenAI-compatible LLM backend** (Ollama, LM Studio, OpenRouter, OpenAI, Groq, Gemini) — [20](20-openai-compatible-backend.md) · deliberately last: the project stays on Claude (subscription or API) until everything else is done, then opens to other models

## Not specified yet

Reviewed and kept for later specs: follow-up cadence, reminders and drafted follow-up messages; application e-mail drafts (never sent); a contract-reading companion for offers (with 17); evaluating a course or portfolio project with the same score logic; company research and contact suggestions; translating the README and UI (needs a string-extraction pass); a LinkedIn-connections cross-reference from the person's own export file.

From the design brief (see [18](18-frontend-redesign.md) §2.4): inline PDF preview with a "what changed vs. my master CV" view; application inspection drawer; extra instructions when building a package by hand; keyboard navigation and a command palette; a Stop run button; live preview while editing the CV or letter; company whitelist ("prefer"); local models (Ollama) as an AI backend.

Ideas reviewed and kept for later specs: match breakdown and keyword coverage of the generated CV; next actions, tasks and follow-up reminders with contacts and drafted outreach messages; answers bank and apply-assistant panel; trust and freshness badges; saved search profiles; learning from what you hide or apply to; a clip bookmarklet; weekly goals; UI in Spanish; `rewrite` tailoring mode; multiple CV variants; more boards (Workable, Recruitee, SmartRecruiters, Himalayas, GetOnBoard, Torre); CSV export and backup; `.ics` export of interviews.

Reviewed and deliberately **not** adopted: scraping LinkedIn, Indeed or Glassdoor with proxies (JobSpy), hosted multi-user deployments with Postgres/Meilisearch/Redis (freehire), Gmail/Notion plug-ins, Telegram or e-mail digests, mass auto-apply, scraping recruiter emails, browser extensions that fill other sites' forms, an interactive terminal inside the web UI, API keys typed into the UI, an "autonomous daemon" framing.

## Decisions

1. Tailoring mode is `select`: the LLM reorders and picks the person's own bullets; code copies the original LaTeX.
2. Packages follow the posting's language; the master CV is translated once per language and reviewed by the person (06 §4.0).
3. Score threshold 75, up to 10 packages per run, a cap of AI calls per run instead of a price (subscription backend).
4. **Everything is manual**: no scheduler, background job or notification. Every stage is started from the CLI or the UI.
5. The README describes only what works today; planned work lives in the specs and in this list.
6. The interview kit and the negotiation helper are on demand and only available at the right stage of an application.
7. Keys for extra sources live only in environment variables and are redacted from every log (14).
8. The CV importer never sends contact details to the LLM and the LaTeX is produced by code (16).
9. The block list lives in `config.yaml` (`search.companies_exclude`); favorites live in the database (11).
10. Insights are computed locally from collected postings; any LLM summary is optional and off by default (13).
11. The project is **MIT licensed** and open to contributions under the rules of spec 19: no source that needs a login or defeats bot protection, nothing that applies for the person, no telemetry.
12. Third-party code is never loaded as a plug-in (no entry-point sources) until a security spec covers it (19 §5).
