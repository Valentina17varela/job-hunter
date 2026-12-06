# 09 — Local web UI

**Status:** LIVING (describes the system as it works today)

Goal: one place, on `http://127.0.0.1:<port>`, to **see** the whole flow (funnel, postings, scores, packages), **run** stages manually with their options, and **follow applications** through the interview process. Everything the UI does is also possible from the CLI; the UI adds visibility, not new logic.

## 1. Principles

- **Local only.** Bound to `127.0.0.1`; refuses requests whose `Host`/`Origin` is not the local server (blocks DNS-rebinding and cross-site POSTs from other web pages). No accounts, no remote access. It shows personal data (CV items, applications), so it must never listen on another interface.
- **Same code path as the CLI.** Runs are launched as subprocesses of `python -m jobhunter ...` and their output is streamed to the page, so the UI cannot behave differently from the CLI. One run at a time.
- **Boring tech.** FastAPI + Jinja2 server-rendered pages, one CSS file, small vanilla JS for actions and log polling. No CDN, no npm, works offline.
- **Never sends anything.** Like the rest of the project, the UI only prepares: it opens PDFs and posting links, and records what the person did.

## 2. Pages

A navy top bar (mascot, the pages, language switch, theme toggle) and, on every page but Home, a four-stage pipeline strip (Search, Score, Package, Apply) with a live count per stage and the next step marked.

| Page | What it shows / does |
|---|---|
| **Home** `/` | Headline banner, the four-stage pipeline (each stage with its count, state and action; the current one is marked *Next* and carries the page's one filled button), notes (quiet applications, a source not enabled), the top matches, applications and upcoming interviews, and the funnel and filter reasons behind a disclosure. The system check appears only when something required fails |
| **Matches** `/jobs` | Tabs (Best matches, All evaluated, Applied, Filtered out, Everything, Favorites), a filter bar that applies as you choose (search, score, sort; *More filters*: source, posted, mode, favorites only), the **top board** and rows. On *Filtered out* each row says which rule discarded it |
| **Posting** `/jobs/<id>` | One quiet column in the stage's frame (spec 28 §9): title, company, score ring, one action bar (the page's one primary, *Open posting*, *Mark as applied*, *Save*, a ⋯ menu), *Why it matches* (with the eligibility and language checks and the quoted sentences), the package when there is one, *Your application* with notes and interviews once you have applied, and the posting text. Seeker's corner line says what is next |
| **Applications** `/pipeline` | Pills *In play* / *Ready to apply* / *Closed* (`?view=`); in play, the cards are grouped by stage in the quiet two-column style, with the stage control (Undo on every change); Seeker's corner line: next interview, quiet applications or ready packages |
| **Documents** `/packages` | Packages as quiet cards: checks pill, the CV and cover-letter PDFs as buttons, a ⋯ menu (posting, other files, delete); Seeker's line: packages to review, or build the missing ones |
| **Search** `/search` | Seeker in the jungle with his binoculars while the companies being found float around him; one run (`find` = fetch, filter, score) and then three options (*See your matches*, *Search again*, *Back home*). `/run` redirects here; every search button in the app opens `/search?start=1` |
| **Add a posting** (dialog) | Link + *Fetch details* (one SSRF-safe request) or pasted text; saved as a `manual` posting that skips the filter |
| **Settings** `/settings` | A side menu showing one section at a time (criteria, AI and documents, sources, CV and letter, system) and one save bar (*Save*, *Save & re-filter*) that enables itself when something changed |

### 2.1 Behavior decisions

- **Everything runs in place:** each button starts a whitelisted run and streams its log into a docked panel on every page; the active run survives navigation and the page refreshes when it finishes. The `search` stage is fetch + filter (no AI), so the first button is free.
- **One filled primary per area**, and it is the next step. Everything else is secondary; row actions live in a **⋯** menu (placed with fixed coordinates so a scrolling parent cannot clip it).
- **Top matches:** a board that always tries to show the best `scoring.top_matches_count` (default 5) postings you have not dismissed: above-threshold first, then the best of the rest clearly labelled *below your threshold*. *Not for me* (optional reason) hides a posting for good and the next best takes its place; the reasons are only counted and produce suggestions, they never change settings. When fewer are scored, a card offers to score the most promising unscored postings (free pre-rank, capped by the call limit) on a button press. `jobhunter top [--fill]` is the CLI twin.
- **Matches filters** live in the address (shareable), debounce 300 ms, and are announced in a live region. *Posted* filters what you see; `search.max_age_days*` decides what the search keeps.
- **Gates** (spec 26): optional work-rights and language checks mark a posting (*Check eligibility*, *Check language*) with the quoted sentence, or filter it out, per setting; silence is never called eligible.
- **Favorites and block list** (spec 11): a star on every row and posting, a note on the posting, *Block this company*.
- **Applications:** *Mark as applied* is a per-posting action; moving a card offers Undo; cards say "applied N days ago".
- **Voice:** second person, buttons carry their verb and amount ("Build 6 packages"), no raw tokens.
- **Interaction:** after an action that reloads the page, scroll and focus are restored; same-origin navigation cross-fades; everything honours `prefers-reduced-motion`.

### 2.2 Editing configuration (security and safety)

- `POST /api/config {updates}` validates with the same pydantic model the CLI uses (numeric bounds included), then rewrites `config.yaml` with `ruamel.yaml` so comments and layout survive (fields left unchanged are not touched at all; a list the person edits loses comments inside it). Writes are atomic (temp file, `fsync`, replace), follow symlinks, keep the file mode, keep `.bak` (previous version) and a one-time `.orig`, and are verified by re-reading the result with the loader the CLI uses (YAML 1.1 quirks such as `NO`/`yes` are quoted).
- Editable sections: `search`, `scoring`, `tailoring`, `llm`, `budget`, `sources`, `latex`, `fx_rates_to_usd`. **Not editable from the UI:** `paths`, and the fields that name a file or a program to run: `llm.claude_path`, `sources.companies_file`, `sources.candidates_file` (they would turn a save into an arbitrary file write or code execution).
- `GET/POST /api/files/{cv|letter|candidates}` read and write only the paths configured in `config.yaml`. The CV is parsed (`% jh:` markers) and the letter template checked for its placeholders before saving; empty CV/letter content, files over 512 KB and non-UTF-8 files are refused. The buttons stay disabled until the file has loaded, so a failed load cannot overwrite a file with nothing.
- `POST /api/jobs/{id}/package/delete` removes a posting's generated folder (only inside `out/`, never following links out of it), forgets its package rows and sends a still-`packaged` posting back to `selected`; a status you recorded (applied...) is kept. If a folder cannot be removed its row stays so the person can retry.

### 2.3 Visual identity

The look is "Flight Deck", documented in the root `DESIGN.md` (palette, type, shapes, components) with the product rules in `PRODUCT.md`. All values live in `static/tokens.css` (light by default, optional dark theme stored in the browser); components in `static/style.css`, which may not contain colour, shadow, size or z-index literals (`tests/test_css.py`). Pages work down to ~390 px. Smoke tests guard: no external assets, one `h1` per page, labelled controls.

### 2.4 Endpoints added by features

- `GET /api/runs/active` (the running run, or `{id: null}`), the run `find` (search and score, no packages) and, for the web runner only (`JH_EVENTS=1`), `@jh {…}` progress lines in the log that the Search screen reads.
- `POST /api/packages/delete {job_ids}` (the Documents selection) and, with `tailoring.delete_closed_packages` on, `POST /api/jobs/{id}/stage` to rejected, withdrawn or ghosted also deletes that posting's package.
- `POST /api/postings/fetch {url}` → extracted fields (one SSRF-safe page fetch) and `POST /api/postings {fields}` → `{id, created, blocked, url}` (spec 10).
- `GET /api/top` (top-board check after a dismissal), `POST /api/jobs/{id}/ignore` (*Not for me* with `reason`), `GET /api/health` (cached 60 s).
- Favorites and block-list endpoints (spec 11): star, note, block company.
- `POST /api/guide/{answer|chip|skip|resume|cv|cvcompile|cvpropose}` (spec 27): the setup conversation and the CV step; answers are parsed by rules and saved through the same writers as `POST /api/config` and `POST /api/files/cv`.

### 2.5 Planned UI additions (specs only)

the guided stage and setup conversation with the guide ([27](27-guided-hunter.md)), the CV importer screens ([16](16-cv-importer.md)), the Offer card and analysis page ([17](17-offer-negotiation.md)), Insights ([13](13-market-insights.md)), the Prep card ([12](12-interview-prep.md)), quality badges ([21](21-posting-quality.md)). Not built; not in the README.

## 3. Runs

- `POST /api/runs {command: [...], dry_run}` accepts only a **whitelist** of commands (`run --stage …`, `refilter`, `companies check|discover`, `cv check`, `doctor`); anything else is rejected. Arguments are never interpolated into a shell.
- State: in-memory registry + a log file per run in `data/runs/`. `GET /api/runs/<id>` returns status (`running|ok|failed`), exit code and the log so far; the page polls it. A second run while one is active gets `409`.
- LLM stages are labelled; the UI shows the configured `max_llm_calls_per_run`.

## 4. Applications and interviews

- `applications` and `interviews` tables (see 02). Stage changes update `jobs.status` and write an `events` row.
- CLI parity: `jobhunter mark <id> applied|screening|interviewing|offer|accepted|rejected|withdrawn|ghosted [--note]`, `jobhunter stats` (funnel and LLM usage).

## 5. Security checklist

- Bound to `127.0.0.1`; `Host` and `Origin` validation middleware on every request; state-changing endpoints are `POST` with JSON only (`Content-Type: application/json` cannot be sent cross-site without a CORS preflight, which is denied).
- PDF/files served only from the configured `out/` directory with path-traversal protection.
- Jinja autoescape on; posting text is untrusted and always escaped.
- No secrets are rendered (API keys are never read by the UI).

## 6. Tests

- `TestClient`: every page renders on an empty and a populated database; filters; actions (mark, move stage, interview CRUD); whitelist and `409`; bad `Host`/`Origin` rejected; path traversal rejected; XSS payload in a posting is escaped.
- Runner tested with a fake command (no real fetch/LLM).

## 7. Acceptance criteria

- [x] `jobhunter ui` starts on localhost and every page loads without console errors.
- [x] A stage can be started from the Run page and its log streams until completion.
- [x] An application can be moved through every stage and an interview scheduled, and the dashboard funnel reflects it.
- [x] Requests with a foreign `Host`/`Origin` are rejected; files outside `out/` cannot be fetched.
