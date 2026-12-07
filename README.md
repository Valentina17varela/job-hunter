# Job Hunter

![](https://img.shields.io/badge/Code-Python_3.12-informational?style=flat&logo=python&logoColor=white&color=3776AB)
![](https://img.shields.io/badge/Web-FastAPI-informational?style=flat&logo=fastapi&logoColor=white&color=009688)
![](https://img.shields.io/badge/Storage-SQLite-informational?style=flat&logo=sqlite&logoColor=white&color=003B57)
![](https://img.shields.io/badge/Documents-LaTeX-informational?style=flat&logo=latex&logoColor=white&color=008080)

**A personal job-search copilot.** It looks for roles on public job boards, keeps only the ones that fit your criteria, rates each one against your CV with an LLM, writes a tailored **LaTeX CV and cover letter** for the best matches, and tracks every application and interview until the offer.

Everything runs on your machine and **only when you press a button**: nothing is scheduled, nothing is sent for you.

<div align="center">

![Home with Seeker](docs/images/stage.png)

</div>

> 🧪 **Try the UI in one minute with fictional data:**:
> ```bash
> uv sync && uv run jobhunter demo --open
> ```

<br>

## 🎯 What it does

| Step | What happens |
|---|---|
| **1. Search** | Downloads postings from public job boards (Greenhouse, Lever, Ashby, Workable, Recruitee, SmartRecruiters and several remote-job aggregators) and removes everything that does not match your criteria: role, seniority, remote, location, salary, key technologies |
| **2. Review matches** | An LLM reads each survivor against your CV, scores it 0-100 and flags **explicit blockers** (country restrictions, work authorization, required time zone) |
| **3. Prepare** | For the best matches, picks and orders the bullets of your CV, writes a one-page cover letter and a recruiter message in the **posting's language**, compiles both PDFs and checks them for invented facts |
| **4. Apply & track** | You apply on the company site. You record it here and follow the application through screening, interviews and offer |


<br>

## 👩🏻‍💻 Implementation

### Architecture

<div align="center" style="max-width: 760px; margin: 0 auto;">

```mermaid
%%{init: {
  'theme': 'base',
  'themeVariables': {
    'background': 'transparent',
    'primaryColor': '#1E293B',
    'primaryTextColor': '#F8FAFC',
    'primaryBorderColor': '#818CF8',
    'lineColor': '#818CF8',
    'tertiaryColor': '#0F172A',
    'clusterBkg': 'transparent',
    'clusterBorder': '#4F46E5',
    'edgeLabelBackground': '#0F172A',
    'fontFamily': 'inter, system-ui, sans-serif'
  }
}}%%
graph TD
    subgraph Sources["Public job boards"]
        ATS["Company boards<br/>Greenhouse · Lever · Ashby<br/>Workable · Recruitee · SmartRecruiters"]
        AGG["Aggregators<br/>Remotive · RemoteOK · WWR<br/>Arbeitnow · Jobicy · The Muse<br/>Get on Board · Himalayas"]
    end

    subgraph You["You (CLI or web UI)"]
        CLI["jobhunter run / ui"]
    end

    subgraph Pipeline["Pipeline: every stage is started by hand"]
        FETCH["1 Fetch + dedupe"]
        FILTER["2 Hard filter<br/>(rules, no AI)"]
        SCORE["3 Score<br/>(LLM, batches)"]
        TAILOR["4 Tailor<br/>(LLM + LaTeX)"]
    end

    DB[("SQLite<br/>data/jobhunter.db")]
    CV["Your LaTeX CV<br/>config/cv/master.tex"]
    OUT["out/DATE/COMPANY-ROLE/<br/>cv.pdf · cover_letter.pdf<br/>message · notes"]
    TRACK["Applications<br/>stages · interviews"]

    ATS --> FETCH
    AGG --> FETCH
    CLI -->|starts| FETCH
    FETCH --> DB
    DB --> FILTER --> DB
    DB --> SCORE
    CV -->|marked items only| SCORE
    SCORE --> DB
    DB -->|selected| TAILOR
    CV --> TAILOR
    TAILOR --> OUT
    OUT -->|you review and apply| TRACK
    TRACK --> DB
```

</div>

1. **Fetch:** every source is a small adapter that returns normalized `Job` objects. A failing source never stops the others; a posting seen twice is stored once, changed content resets its verdict, postings that disappear for 7 days are closed, and the same job on two sources is marked duplicate (the company board wins).

2. **Filter:** deterministic rules in a fixed order (age, company block list, excluded and wanted titles, seniority, remote, location, technologies, salary). Each rejection stores a reason, so `explain` and the UI can say exactly why a posting was dropped. 25,000 postings are evaluated in under a second.

3. **Score:** postings that pass are rated in **batches** (about 8 per LLM call) against a plain-text digest of the marked parts of your CV. The prompt only allows blockers that the posting states explicitly. Scores are cached by `(posting content, CV, context, prompt version)`, so nothing is scored twice.

4. **Tailor:** one LLM call returns which bullets to keep and in what order, the cover letter and the recruiter message. Code then copies your **original LaTeX** for the chosen bullets, trims it deterministically to your page limit, fills the letter template, compiles both PDFs and runs the checks (ids, numbers, technologies, clichés, length, pages).

5. **Track:** you apply yourself and record it. Stages and interviews show on Applications.

### Posting lifecycle

<div align="center" style="max-width: 760px; margin: 0 auto;">

```mermaid
%%{init: {
  'theme': 'base',
  'themeVariables': {
    'background': 'transparent',
    'primaryColor': '#1E293B',
    'primaryTextColor': '#F8FAFC',
    'primaryBorderColor': '#818CF8',
    'lineColor': '#818CF8',
    'fontFamily': 'inter, system-ui, sans-serif'
  }
}}%%
stateDiagram-v2
    [*] --> new: fetched
    new --> filtered: fails a rule
    new --> passed: passes every rule
    passed --> scored: rated by the LLM
    scored --> selected: score ≥ threshold (top N)
    scored --> below_threshold: score < threshold
    selected --> packaged: CV + letter built
    below_threshold --> packaged: built by hand
    filtered --> packaged: built by hand
    packaged --> applied: you apply
    selected --> applied: you apply
    applied --> replied: screening / interviews / offer
    applied --> rejected: rejected / withdrawn / no response
    replied --> rejected
    new --> closed: disappeared from the source
```

</div>

### Data modeling

<div align="center" style="width: 80%; max-width: 560px; margin: 0 auto;">

```mermaid
%%{init: {
  'theme': 'base',
  'themeVariables': {
    'background': 'transparent',
    'primaryColor': '#0F172A',
    'primaryTextColor': '#FFFFFF',
    'primaryBorderColor': '#818CF8',
    'lineColor': '#818CF8',
    'tertiaryColor': '#1E293B',
    'attributeBackgroundColorOdd': '#1E293B',
    'attributeBackgroundColorEven': '#0F172A',
    'attributeColor': '#F8FAFC',
    'entityBorder': '#818CF8',
    'fontFamily': 'inter, system-ui, sans-serif'
  }
}}%%
erDiagram
    JOBS ||--o{ SCORES : "rated"
    JOBS ||--o{ PACKAGES : "documents"
    JOBS ||--o| APPLICATIONS : "applied to"
    JOBS ||--o{ INTERVIEWS : "has"
    JOBS ||--o{ EVENTS : "history"

    JOBS {
        int id PK
        string source
        string external_id "UNIQUE with source"
        string company
        string title
        string location
        string remote "remote, hybrid, onsite, unknown"
        int salary_max
        string status
        string filter_reason
        string content_hash
    }
    SCORES {
        int job_id FK
        int score "0-100"
        json reasons "verdict, matches, gaps, red_flags"
        string profile_hash
        string prompt_version
    }
    PACKAGES {
        int job_id FK
        string path
        bool verified
    }
    APPLICATIONS {
        int job_id PK
        string stage
        string notes
    }
    INTERVIEWS {
        int id PK
        int job_id FK
        string kind
        string scheduled_at
        string outcome
    }
    EVENTS {
        int job_id FK
        string from_status
        string to_status
        string note
    }
```

</div>

`favorites` (bookmarks, kept apart from the posting status), plus two more tables, `fetch_log` (what each source returned, or why it failed) and `llm_calls` (tokens and cost of every call), explain what the tool did and what it cost. Migrations are versioned in `db.py`.

### Web UI

`uv run jobhunter ui --open` serves a local dashboard on `127.0.0.1`. Every button runs the same command as the CLI and streams its log into a panel on the page.

| | |
|---|---|
| ![Matches](docs/images/matches.png) **Matches:** a quiet grid of cards under a short title, with Seeker reading in the corner | ![Detail](docs/images/job-detail.png) **Posting detail:** one quiet column: title, score ring, one action bar, why it fits, documents, notes and interviews |
| ![Applications](docs/images/applications.png) **Applications:** in-play cards grouped by stage, with *Ready to apply* and *Closed* one pill away | ![Search](docs/images/search.png) **Search:** Seeker with his binoculars in the jungle while the companies being found float around him |
| ![Settings](docs/images/settings.png) **Settings:** grouped panels, one section at a time, a save pill only when needed | ![Dark theme](docs/images/dark.png) **Dark theme:** optional, one click in the top bar (light is the default) |
| ![Mobile](docs/images/mobile.png) **Small screens:** usable down to about 390 px |
| ![Home in Spanish](docs/images/stage-es.png) **Home in Spanish:** the same stage with the language switch on ES | |

### Observations

- **Filtering before the LLM.** 99% of postings are discarded by free, explainable rules. The LLM only sees what is worth reading, which is why a full run costs a few calls instead of thousands.
- **The LLM never writes your CV.** In `select` mode it returns bullet ids; code copies your original LaTeX. Contact details live in the preamble, which is never sent to the LLM.
- **No API key required.** The default backend runs `claude -p` with your own Claude subscription login; `anthropic_api` is available if you prefer a key. Extended thinking is disabled for scoring: a batch went from about 2 minutes to about 11 seconds with the same verdicts.
- **Only explicit blockers count.** The first scoring trial marked every "USA" posting as a blocker; the prompt now requires the posting to state a restriction (residency, work authorization, time zone, excluded country).
- **Everything is manual.** There is no scheduler. The UI only listens while `jobhunter ui` is running, and it rejects requests from other hosts, other origins and non-JSON writes.
- **Packages are replaced atomically.** A rebuild is written in a temporary folder and swapped in, so a failed run never leaves half old, half new files.

<br>

## ⚙️ How To Run

You need macOS or Linux (Windows through WSL), [`uv`](https://docs.astral.sh/uv/) and a LaTeX engine ([tectonic](https://tectonic-typesetting.github.io) or TeX Live with `latexmk`). On macOS: `brew install uv tectonic`. Other systems and Docker: [`docs/SETUP.md`](docs/SETUP.md).

```bash
uv tool install git+https://github.com/Valentina17varela/job-hunter
mkdir my-job-search && cd my-job-search
jobhunter init            # creates config/ (never overwrites, keeps your files out of git)
claude auth login         # the default AI backend uses your Claude subscription, no API key
jobhunter ui --open       # everything else happens here
```

On first run **Seeker** asks what you are looking for, one question at a time, and at the end for your LaTeX CV (paste it or choose the file). From then on: **Search**, review your **Matches**, build packages, apply on the company site and track it in **Applications**. Settings edits everything you answered (and your CV, letter template and company list); changes are saved to `config/config.yaml` keeping your comments, with a `.bak` of the previous version.

**Working from a clone** (to change the code): `git clone https://github.com/Valentina17varela/job-hunter && cd job-hunter && uv sync`, then `uv run jobhunter ui --open`.

**Your LaTeX CV** goes in `config/cv/master.tex` with `% jh:` comments that mark which bullets the tool may choose; everything else, including your contact details, is copied untouched and never sent to the AI. The format and the `jobhunter cv check` command are in [`specs/07-cli-config.md`](specs/07-cli-config.md).

**Commands, configuration and sources:** every screen has a command-line twin (`jobhunter --help`), documented in [`specs/07-cli-config.md`](specs/07-cli-config.md); all settings are in [`config/config.example.yaml`](config/config.example.yaml); the sources are in [`docs/SUPPORTED_SOURCES.md`](docs/SUPPORTED_SOURCES.md).

<br>

## ❓ Troubleshooting

| Symptom | Fix |
|---|---|
| `Config file not found: config/config.yaml` | Run `jobhunter init` in your workspace folder |
| `doctor` says the LLM is not logged in | Run `claude auth login` in your own terminal |
| `uv` or `tectonic` not found | `brew install uv tectonic` and make sure `/opt/homebrew/bin` is in your `PATH` |
| First LaTeX compile takes about a minute | Normal: `tectonic` downloads packages once |
| Too few postings pass | Open *Filtered out* in Matches and pick a reason: the one that removes the most is the rule to loosen |
| A package says **REVIEW** | Open its `notes.md`: it lists the failed checks; the files are still there to edit by hand |
| Want to start over | Delete `data/jobhunter.db`; it is recreated on the next run |

## 🤝 Contributing

Contributions are welcome: start with [`CONTRIBUTING.md`](CONTRIBUTING.md) (set-up in three commands, the spec-first flow and what the project does not accept). Adding a job board is one module, one fixture and one test: [`docs/ADDING_A_SOURCE.md`](docs/ADDING_A_SOURCE.md). Questions and the sources that exist: [`docs/FAQ.md`](docs/FAQ.md), [`docs/SUPPORTED_SOURCES.md`](docs/SUPPORTED_SOURCES.md). Security reports: [`SECURITY.md`](SECURITY.md). CI runs lint, tests and `scripts/check_docs.py` (keeps the README, the specs and the example config in sync with the code).

## 📄 License

[MIT](LICENSE) © 2026 Valentina Varela Alzate. The fonts (Bricolage Grotesque, Atkinson Hyperlegible Next, Spline Sans Mono) keep their own licences next to the files in `static/fonts/`.
