# 07 — CLI, config and privacy

**Status:** LIVING (describes the system as it works today)

## 1. Commands

Every command that reads settings accepts `--config FILE` (default `config/config.yaml`).

| Command | What it does |
|---|---|
| `jobhunter run` | Full pipeline (fetch → filter → score → tailor → export) |
| `jobhunter run --stage fetch\|filter\|score\|tailor` | A single stage |
| `jobhunter run --dry-run` | Shows what it would do and the estimated cost, without calling the LLM |
| `jobhunter refilter` | Re-applies filters to already-downloaded postings; prints how many each rule rejected |
| `jobhunter review` | Lists packages pending review (score, company, link) |
| `jobhunter show <id>` | Posting detail + score + package path |
| `jobhunter explain <id>` | Why it was filtered / its score |
| `jobhunter mark <id> applied\|replied\|rejected\|closed [--note]` | Updates status |
| `jobhunter top [--count N] [--fill] [--dry-run]` | Best matches board; `--fill` scores the best unscored postings to refill it (spec 09 §2.1) |
| `jobhunter favorite <id> [--note TEXT] [--remove]` / `jobhunter favorites` | Star/unstar a posting; list the starred ones (spec 11) |
| `jobhunter stats` | Funnel (fetched → passed → scored → packaged → applied → replied) and cumulative cost |
| `jobhunter companies check` | Validates `companies.yaml` slugs (200 vs 404) |
| `jobhunter companies discover` | Probes names in `company_candidates.txt` and adds boards that exist to `companies.yaml` |
| `jobhunter calibrate [--count N]` | Scoring calibration (see 05) |
| `jobhunter letter init` | Copies the bundled `letter_template.example.tex` to `config/cv/letter_template.tex`; the person edits the three header lines |
| `jobhunter ui [--port 8765] [--open] [--bind ADDRESS] [--allow-host HOST]` | Starts the local web UI (see 09). `--bind` and `--allow-host` are for containers: they print a warning and the Host allow-list still only accepts local names plus the one given |
| `jobhunter demo [FOLDER] [--port N] [--open] [--no-serve]` | Writes a fictional workspace (default `data/demo/`) and starts the UI on it |
| `jobhunter init [FOLDER] [--sample-cv]` | Creates `config/` from the bundled examples; never overwrites; adds personal paths to `.gitignore` |
| `jobhunter add --title T --company C [--url] [--location] [--remote] [--salary-min] [--salary-max] [--currency] [--text-file] [--score] [--package]` | Adds a posting found elsewhere (spec 10) |
| `jobhunter cv init [--output FILE]` | One-time helper: proposes `jh:` markers and IDs for a plain LaTeX CV (output reviewed by the person) |
| `jobhunter cv check` | Validates `master.tex` markers (unique IDs, balanced sections) and compiles it |
| `jobhunter cv translate --lang <code>` | One-time translation of the master CV items/labels into `config/cv/translations/<code>.json` for the person to review |
| `jobhunter doctor` | Checks the LaTeX toolchain, config, and the LLM backend (`claude` logged in, or API key) |

## 2. Full `config.yaml` (reference)

The committed template is `config/config.example.yaml`; each person copies it to `config/config.yaml`, which is gitignored (as are `config/companies.yaml`, `config/cv/`, `data/` and `out/`), so the repository contains only code and examples.

```yaml
sources:                           # see 03-sources.md
  aggregators: [remotive, remoteok, weworkremotely, arbeitnow, jobicy]
  wwr_categories: [remote-programming-jobs, remote-back-end-programming-jobs]
  arbeitnow_pages: 3
  companies_file: config/companies.yaml
  candidates_file: config/company_candidates.txt
  max_concurrency: 5
  max_per_host: 2
  stale_days: 7

search: { ... }                    # see 04-filtering.md

llm:
  backend: claude_cli              # claude_cli (subscription) | anthropic_api (API key)
  claude_path: claude              # executable for claude_cli
  timeout_seconds: 180             # per call
  max_attempts: 3
  effort: low                      # claude --effort
  max_thinking_tokens: 0           # 0 = extended thinking off (fast, cheap)

scoring:
  model: haiku                     # alias for claude_cli; e.g. claude-haiku-5-5 for the API
  score_threshold: 75
  batch_size: 8                    # postings per LLM call
  max_description_tokens: 1500
  max_profile_tokens: 3000
  candidate_context: ""            # ← where you live and how you can work; read by the scorer
  use_batch: false                 # API backend only

tailoring:
  model: sonnet                    # alias for claude_cli; e.g. claude-sonnet-5-5 for the API
  mode: select                     # select | rewrite
  max_packages_per_day: 10
  languages: ["en", "es"]          # package language = posting language if it is in the list, else "en"
  tone: ""                         # ← defined by the person
  max_cv_pages: 1
  delete_closed_packages: false    # true = delete the package when its application is closed

latex:
  engine: auto                     # auto (tectonic, else latexmk) | tectonic | latexmk
  timeout_seconds: 60

budget:
  max_llm_calls_per_run: 60        # claude_cli backend
  daily_budget_usd: 1.00           # anthropic_api backend

fx_rates_to_usd: { EUR: 1.08, COP: 0.00025, GBP: 1.27 }   # manual updates

paths:
  cv_master: config/cv/master.tex
  letter_template: config/cv/letter_template.tex
  db: data/jobhunter.db
  out: out/
```

## 3. Environment variables

| Variable | Use |
|---|---|
| `ANTHROPIC_API_KEY` | Only for `llm.backend: anthropic_api`. Never in files or logs. Ignored (and stripped) by the default `claude_cli` backend, which uses your `claude auth login` session |

## 3.1 Planned commands (specs only)

`jobhunter add` ([10](10-manual-postings.md)), `jobhunter favorite|favorites` ([11](11-favorites-and-blocklist.md)), `jobhunter prep` ([12](12-interview-prep.md)), `jobhunter insights` ([13](13-market-insights.md)), `jobhunter cv import` ([16](16-cv-importer.md)), `jobhunter offer` ([17](17-offer-negotiation.md)); `jobhunter ui` will create `config/config.yaml` when it is missing ([15](15-onboarding-wizard.md)).

## 4. No automatic runs

Everything is triggered by the person: `jobhunter run ...` in a terminal or the buttons of the web UI (`jobhunter ui`). The project deliberately ships no scheduler, daemon or notification; the web UI only listens while `jobhunter ui` is running.

## 5. Privacy and data limits

- **Sent to the LLM:** plain text of the `jh:`-marked items from `master.tex` (or a summary of them) and the posting text.
- **Never sent:** the LaTeX preamble and everything outside `jh:` markers (header with name, phone, email, address, links). Those parts are copied verbatim into the output by code.
- **Must not be inside `jh:` items:** phone, address, documents, date of birth, current salary. A check on load warns if it detects such patterns inside marked items and asks for confirmation.
- Logs: no CV content or full LLM responses by default (`--verbose` enables them).

## 6. Logging

Standard `logging`, INFO level by default. Summary at the end of `run`:

```
fetched 1,240 · new 87 · passed 22 · scored 22 · selected 6 · packaged 6
LLM cost today: $0.18 / $1.00
```

## 7. Acceptance criteria

- [x] `--dry-run` makes no network call to the LLM (`tests/test_scoring.py` dry-run case, `tests/test_cli_doctor.py::test_run_dry_run_lists_sources`).
- [x] Invalid config → clear error with the field (`tests/test_config.py::test_invalid_field_reports_path`, `test_invalid_yaml`).
- [x] Without a logged-in `claude` (or an API key for the API backend), the fetch and filter stages work; score/tailor fail with an actionable message (`claude auth login`) (`tests/test_cli_doctor.py` missing-CV cases, message in `llm.py`).
- [x] Marked items with detected sensitive data → warning (`cv check`; `tests/test_latex.py::test_sensitive_warnings_only_look_at_marked_text`).
- [x] `jobhunter doctor` reports the LaTeX engine found, compiles a minimal document and `master.tex`, and exits non-zero with an actionable message if either fails. Each failing check also prints a `fix:` line for the detected system (`macos`, `linux`, `wsl`, `docker`, `windows`), with the exact install command and a link into `docs/SETUP.md` (`tests/test_cli_doctor.py`).

## 8. Command reference and CV markers (moved from the README)

### 8.1 Commands

Every command that reads settings accepts `--config FILE` (default `config/config.yaml`).

| Command | What it does |
|---|---|
| `jobhunter init [FOLDER] [--sample-cv]` | Create `config/` (config, letter template, optional sample CV) from the bundled examples; never overwrites, updates `.gitignore` |
| `jobhunter demo [FOLDER] [--port N] [--open] [--no-serve]` | Create a workspace with fictional data and start the UI on it |
| `jobhunter ui [--port N] [--open] [--bind ADDRESS] [--allow-host HOST]` | Local web UI on `127.0.0.1`. `--bind` and `--allow-host` exist for containers only (a warning is printed); the UI still refuses any other Host |
| `jobhunter add --title T --company C [--url U] [--location L] [--remote MODE] [--salary-min N] [--salary-max N] [--currency CUR] [--text-file F] [--score] [--package]` | Add a posting you found elsewhere |
| `jobhunter run [--stage search\|fetch\|filter\|score\|tailor] [--dry-run]` | Run the pipeline or one stage. `search` = fetch + filter |
| `jobhunter run --stage tailor --job ID [--limit N] [--force]` | Build packages for exactly these postings, whatever their status |
| `jobhunter refilter` | Re-evaluate every stored posting after changing `search` |
| `jobhunter explain ID` | Why a posting passed or was rejected, with the matching text |
| `jobhunter review` | Packages waiting for you |
| `jobhunter mark ID STAGE [--note]` | `applied`, `screening`, `interviewing`, `offer`, `accepted`, `rejected`, `withdrawn`, `ghosted` |
| `jobhunter top [--count N] [--fill] [--dry-run]` | Show your best matches; `--fill` scores the most promising unscored postings when there are fewer than the target (`--dry-run` says what would run) |
| `jobhunter favorite ID [--note TEXT] [--remove]` | Star a posting (any status), optionally with a note, or remove its star |
| `jobhunter favorites` | List starred postings, newest first |
| `jobhunter stats` | Funnel, rejections by rule, applications by stage, LLM usage |
| `jobhunter calibrate [--count N]` | Say y/n to the AI's verdicts to measure how well it matches your judgement |
| `jobhunter cv check \| init [--output FILE] \| translate` | Validate/compile your CV, propose markers, translate once |
| `jobhunter letter init` | Create your cover-letter template from the example |
| `jobhunter companies discover \| check` | Grow / validate the list of company boards |
| `jobhunter doctor` | Check Python, config, LLM login and LaTeX; under each problem it prints a `fix:` line for your system (macOS, Linux, WSL, Windows, Docker) |

### 8.2 Your LaTeX CV

`config/cv/master.tex` is your own LaTeX CV plus `% jh:` comments that say which parts the tool may select. Compiling it still gives your original CV. Everything outside the markers, including your header with name and contact details, is copied untouched and **never sent to the LLM**.

```latex
% jh:section experience
\section*{WORK EXPERIENCE}
% jh:entry exp-acme required          % a job or project; "required" = never dropped
\noindent \textbf{Software Engineer, Acme} \\
% jh:item exp-acme-1 tags=python,aws  % one bullet (ends at the next marker or a blank line)
• Cut latency by 40\% \\
% jh:item exp-acme-2
• Built an API \\
% jh:endentry
% jh:endsection
```

`uv run jobhunter cv check` validates the markers and compiles the file; `uv run jobhunter cv init plain.tex` proposes markers for a CV that uses `\item`. For postings in another language, `uv run jobhunter cv translate --lang es` translates your CV once into a file you review.
