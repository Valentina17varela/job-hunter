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
8. [x] Local web UI: Home, Matches, Applications, Documents, Search, Settings — [09](09-web-ui.md)
9. [x] Settings editor in the UI (criteria, AI, sources, CV, letter, company list) with safe writes — [09](09-web-ui.md)
10. [x] Build a package by hand for any posting; delete generated documents — [09](09-web-ui.md)
11. [x] Favorites and company block list — [11](11-favorites-and-blocklist.md)
12. [x] Add a posting by hand (URL or pasted text), scored and packaged on its own — [10](10-manual-postings.md)
13. [x] Frontend: identity, mascot, self-hosted fonts, optional dark theme, and the "Flight Deck" look (later replaced by the quiet stage of tasks 21 and 22)
14. [x] Matches: *Posted* (freshness) filter and filters that apply as you choose
15. [x] Always five best matches: Top matches board, *Not for me* with suggestion-only reasons, one-click fill
16. [x] Get on Board and Himalayas sources (keyless; verified live, 8 matches on the author's criteria) — [14 §7.1](14-new-sources-api-keys.md)
17. [x] The Muse as a new source (keyless, optional key, rate-limit aware) and credential redaction for keyed sources — [14](14-new-sources-api-keys.md)
18. [x] Open source ready: MIT license, CI, contribution files, source registry, `jobhunter init`/`demo`, Docker, user docs, `doctor` fix hints
19. [x] Agent-ready repository: `CLAUDE.md` (commands, definition of done, code map), `AGENTS.md`, `specs/README.md` (index, statuses, template); specs 00-09 brought up to date
20. [x] Demo workspace (`scripts/seed_demo.py`) and README
21. [x] **The guide** (Seeker): setup conversation, CV step, sprite animation, ES | EN for the whole interface, Home as a minimal stage — [27](27-guided-hunter.md)
22. [x] **Minimal, guided pages**: Seeker as a companion outside Home; Matches, posting, Applications, Documents, Search and Settings redesigned — [28](28-minimal-pages.md)
23. [ ] **Eligibility and language gates, skill gaps, package checks (ATS, requirement coverage), submitted archive and follow-up drafts** — [26](26-eligibility-gaps-followups.md) · five slices; slice 1 (gates) done, 2 to 5 pending
24. [ ] **More keyless sources**, one task each: Landing.jobs, JustJoin.it, 4 Day Week, Jobspresso, CryptocurrencyJobs, Hacker News "Who is hiring?" — [14 §7](14-new-sources-api-keys.md)
25. [ ] **More company-board ATS**: BambooHR, Breezy HR, Jobvite (Workable, Recruitee and SmartRecruiters are built) — [14 §7](14-new-sources-api-keys.md)
26. [ ] **Recruiter outreach**: for a match, find a public contact (recruiter or team) and draft a cold email; a much better recruiter message than today's 80-word one — [29](29-recruiter-outreach.md)
27. [ ] **Market insights**: skills demand, gaps vs your CV, what a single rule discards, pay — [13](13-market-insights.md) · gains from The Muse and some weeks of data
28. [ ] **Interview preparation**, only when an application moves to interviews: researches the company and prepares the interview around what it is looking for — [12](12-interview-prep.md)
29. [ ] **Funnel patterns**: which sources and companies advance or ghost you — [13 §12](13-market-insights.md) · needs weeks of real data

## Not adopted

Reviewed and deliberately **not** adopted: scraping LinkedIn, Indeed or Glassdoor with proxies, hosted multi-user deployments with Postgres/Meilisearch/Redis, Gmail/Notion plug-ins, Telegram or e-mail digests, mass auto-apply, browser extensions that fill other sites' forms, an interactive terminal inside the web UI, API keys typed into the UI, an "autonomous daemon" framing. Recruiter e-mails are no longer on this list: task 26 looks for **public** contacts only, one posting at a time, and never sends anything.

## Decisions

1. Tailoring mode is `select`: the LLM reorders and picks the person's own bullets; code copies the original LaTeX.
2. Packages follow the posting's language; the master CV is translated once per language and reviewed by the person (06 §4.0).
3. Score threshold 75, up to 10 packages per run, a cap of AI calls per run instead of a price (subscription backend).
4. **Everything is manual**: no scheduler, background job or notification. Every stage is started from the CLI or the UI.
5. The README describes only what works today; planned work lives in the specs and in this list.
6. The interview preparation is on demand and only available once an application moves to interviews.
7. Keys for extra sources live only in environment variables and are redacted from every log (14).
8. The block list lives in `config.yaml` (`search.companies_exclude`); favorites live in the database (11).
9. Insights are computed locally from collected postings; any LLM summary is optional and off by default (13).
10. The project is **MIT licensed** and open to contributions under the rules of `CONTRIBUTING.md`: no source that needs a login or defeats bot protection, nothing that applies for the person, no telemetry.
11. Third-party code is never loaded as a plug-in (no entry-point sources) until a security spec covers it (`docs/ADDING_A_SOURCE.md`).
