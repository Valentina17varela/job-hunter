# 27 — Seeker, the guide: an assisted way to use the app

**Status:** IN PROGRESS (slices 1 and 3 are built; slice 4 is built; slices 2 and 6 are built; 7 is not (5 was dropped))

Supersedes the first-run wizard (old spec 15): the setup questions are asked by the mascot, in a conversation, instead of a form wizard. The CV importer ([16](16-cv-importer.md)) stays as the path for people without a LaTeX CV.

## 1. Problem

Today the app is a set of pages and buttons: to get value you have to know the order (set criteria, load a CV, search, score, package) and press things in it. A newcomer does not know where to start, and even the author navigates more than the task needs. The mascot is decoration. The goal is the opposite: the app **leads**, the person answers and decides.

## 2. Goal

The page opens minimal. **The guide** (the sunglasses eagle, named **Seeker**; "Hunter" is how the app addresses *you*, the one hunting for jobs) is the guide:

- **Setup not done** (no CV, no criteria): he greets you ("Hello, Hunter! To start our search I need to know a little about you": he calls *you* Hunter) and asks the questions that Settings asks today, one at a time. You answer by **typing** and he saves each answer to the real config through the existing safe writers. He also asks for your **LaTeX CV** (paste or upload).
- **Setup done:** he asks "What do you want to do today?" and raises his wing to reveal the options as chips: *See my matches*, *Search for new jobs*, *Build packages*, *My applications*, *My documents*, *Settings*.
- A small **ES | EN** switch changes the language of the **whole page** (English by default).
- A section to review what was saved stays: **Settings** (and a "See what I saved" link from the conversation).

Nothing in the principles changes: manual only (every action is the person's answer or click), nothing sent anywhere, no invented facts, security rules of spec 09.

It is built in slices (§8); each is shippable.

## 3. The stage (Home)

- `/` becomes **the stage**: a centered sprite of the guide, a speech bubble, the answer box (text and send) or the option chips. The pipeline strip, KPIs and the lists of today's Home move to **Dashboard** (`/dashboard`), reachable from a quiet link in the top bar and from the chips (*See where everything stands*). Other pages are unchanged.
- The top bar stays (mascot, pages, theme, new language switch) so nothing becomes unreachable; on the stage it is visually quieter.
- States of the conversation are derived from real data each time (no hidden wizard state): a checklist computed from config and files (§4); the only stored state is a small `app_state(key, value)` table (`guide_dismissed`, `guide_language`, the index of the question being asked) so closing the tab and coming back resumes.
- *Skip for now* on every question; the stage then offers the options that need nothing (search is free) and says what is missing for scoring or packages.

## 4. The questions (setup flow)

Scripted and ordered; each question knows what it writes. Skipped or unanswered ones appear again as "I still need to know…" until done or dismissed.

| # | The guide asks | Writes |
|---|---|---|
| 1 | Your LaTeX CV (paste or upload; "I do not have one" → the importer of spec 16 when it exists, until then a link to `cv init`) | `config/cv/master.tex` via the files endpoint, validated like `cv check` |
| 2 | Which roles do you want? | `search.titles_include` |
| 3 | Any words you do not want in the title? | `search.titles_exclude` |
| 4 | What seniority? | `search.seniority` |
| 5 | Remote, hybrid or on-site? | `search.work_mode` |
| 6 | Where can you work? (countries or regions you hold work rights in) | `search.locations_allowed`, `search.eligibility.can_work_in` |
| 7 | Which languages do you speak, and how well? | `search.languages` |
| 8 | Minimum yearly pay (any currency or period; shown converted) | `search.salary.min_usd` |
| 9 | Technologies you want to see | `search.keywords_include` |
| 10 | Anything the AI should know about you (where you live, deal-breakers) | `scoring.candidate_context` |
| 11 | (No question) a quiet check of LaTeX and the AI engine; if something is missing he says what and the exact command to run | read-only doctor checks |

After the last answer he proposes the first search (a button).

## 5. How an answer becomes a setting

- **Rules only, no LLM.** Lists ("backend, python, platform"), choices (remote / hybrid / on-site), numbers, levels and countries are parsed by code, and the guide replies "Got it! …" with chips of what he understood so you can fix or remove one. Pay accepts "4000 usd a month" and converts to the annual USD the filter uses, showing the arithmetic. A question that code cannot read gets a short example and is asked again; nothing wrong is saved.
- **Open text** (question 10, "what the AI should know about you") is stored exactly as typed.
- All writes go through `POST /api/config` / `POST /api/files/…` (same validation, `.bak`, atomic write). There is no second place where answers live: **`config.yaml` stays the single source of truth**, and Settings always shows exactly what the guide saved.
- Contact details in the CV never go to an LLM (spec 06).

## 6. Voice: dropped

- **No voice input.** Speech recognition would send audio to a cloud service, so it is out; answers are typed.
- **No reading aloud either:** dropped from the plan by the author (not scheduled; the stage is text and animation only).

## 7. The guide's animation

- Source art: the sprite sheet the author made (7 poses: two relaxed standing, arm out, arms crossed, hand on chest with wing raised, wing up, wing fully up) plus two large single frames (standing, waving). They have a white background and are cut by code into **transparent** frames of one canvas size, optimized (WebP with alpha, about 20–40 KB each) under `src/jobhunter/web/static/img/hunter/`; the originals are kept in `design/brand/mascot/`.
- Frames as separate images (not GIF: its alpha is on/off and edges look jagged; not video: no alpha without WebM). A small script-free CSS/JS component swaps frames; states:
  - **idle:** the two standing poses alternating slowly (breathing);
  - **listen/think:** arms crossed;
  - **explain:** arm out;
  - **greet and present options:** hand-on-chest → wing up → wing fully up, then the chips appear;
  - **done:** one wave.
- `prefers-reduced-motion`: a single static pose, chips appear without animation. The sprite has `alt` text only where it carries meaning; decoration is `aria-hidden`. The bubble text is real text in a live region so screen readers get the conversation.
- The mascot art is never redrawn or altered by code beyond cutting the background and resizing (brand rule in `PRODUCT.md`).

## 8. Slices

1. **Assets and stage (done).** Cut and optimize the frames from the sprite sheets; the sprite component and its states; the stage at `/` with greeting, option chips and the wing-raise reveal; `/dashboard` with today's Home. English only at this point.
2. **Language infrastructure.** `ES | EN` switch (cookie `jh_lang`, default English), string catalogs, `t()` for templates and the same dictionary for scripts, a test that every key exists in both languages. The stage, the top bar and the guide are translated first.
3. **Setup conversation (done; the author moved language to the end, so the order is 3, 4, 2, 6, 7).** `app_state`, the checklist, questions 2–10 with the rule-based parsers, "Got it" chips, skip and resume, writes through the existing endpoints.
4. **CV step.** Paste or upload LaTeX, validate and compile with the existing checks, clear errors with the offending line; link to the importer path.
5. *(Reading aloud was here; dropped from the plan, the number stays so references hold.)*
6. **The rest of the UI in Spanish.** Page by page (Matches, posting, Applications, Documents, Actions, Settings, dialogs, toasts, errors, filter reasons), each page translated and tested before the next.
7. **Close.** README and screenshots (both languages), `DESIGN.md` for the stage and the sprite, roadmap and index.

## 9. Tests

- The checklist and the state of the stage are derived from config and files; a complete setup shows the options, an empty one shows question 1.
- Each question parser (lists, choices, pay with period and currency, languages with level, work rights) with good and bad input; a wrong answer never writes.
- Answers land in `config.yaml` through `/api/config` and a stale or invalid value is rejected with the field error shown by the guide; Settings shows the same values.
- The conversation makes no LLM call at all.
- The language switch changes every translated string, is remembered in a cookie and defaults to English; both catalogs have the same keys (a test fails on a missing key or on a page rendering a raw key).
- Reduced motion renders one static frame; the bubble is a live region; sprites have no external URL; no outbound request.
- Existing pages and the 515 tests keep passing; `/` content moves to `/dashboard` without breaking links.

## 10. Decisions (answered by the author)

1. **Voice listening: dropped.** Typed answers only.
2. **Language:** `ES | EN` translates the **whole page**, English by default (slices 2 and 6).
3. **Reading aloud: dropped for now** (was: yes, opt-in). Not scheduled.
4. **Dashboard:** today's Home moves to `/dashboard`; the stage replaces `/`.
5. **Free text: rules only**, no LLM (the slice with LLM interpretation is gone).
6. **Sprites:** the author provides the full motion sprite sheets and the code animates them. **The character is named Seeker** (the app calls *you* "Hunter"); the name is one constant, `guide.GUIDE_NAME`.
7. **Default language:** English.

## 11. Out of scope

A free-form chatbot that decides things, autonomous actions, sending anything, memory of past conversations beyond the saved answers, the guide changing settings without the person confirming.

## 12. Slice 1: what was built

- **Sprites.** The author's ten sheets (`design/brand/mascot/`: stand, hi, options, talking, confused, celebration, notes, search, walk and an unused wing-up sheet) are cut by `scripts/build_sprites.py` (`uv run scripts/build_sprites.py`; Pillow, NumPy and SciPy as inline script dependencies) into transparent, feet-aligned WebP strips with one canvas size (516×570) and a manifest in `static/img/seeker/` (about 2 MB for ten clips, each loaded only when played). The script refuses to run if a sheet yields an unexpected number of frames.
- **Clips (animation: frames, rate).** `idle` 8 at 5 fps, `greet` 7 at 8, `options` 9 at 7, `talk` 12 at 8, `think` 4 at 4, `confused` 12 at 6, `celebrate` 9 at 8, `notes` 12 at 7, `search` 8 at 6, `walk` 8 at 9.
- **Workarounds for frames that were unusable.** The 8th frame of `hi` has its wing cut off by the sheet edge, so *greet* uses 7. The first wing-up sheet (`left-wing-up`) shows the head in 3/4 view and would jump against the frontal idle, so it is not used; *options* uses the new frontal sheet. There is no dedicated "thinking" sheet: *think* loops the head-scratch frames of `confused`. The *talking* sheet came out darker and more saturated than the standing one, so its colours are matched to the standing sheet (per channel, on the character's pixels only). White pockets that the outline closes between an arm and the body (background, not art) are removed; the beard, the ID card and the CV stack are kept.
- **Stage.** `/` (`stage.html`, `guide.py`, `seeker.js`): Seeker walks in from the left, greets (the bubble appears), then, if setup is done (a CV that parses with its markers and at least one wanted title), asks what to do today and plays *options*; the six options appear when the wing is up and he returns to *idle*. If something is missing he says what and offers *Let's set it up* (to Settings until the conversation of slice 3) and *See where everything stands*. The setup state is recomputed from config and files on every load. Reduced motion shows one still frame and everything at once. The previous Home is `/dashboard` and the nav has both.
- **Revision after review.** The stage has no menu bar (only the theme toggle remains), a white background with a faint amber glow, a stronger shadow plus a ground shadow under Seeker, and the options are a scroll-snap carousel of **tickets** (index, dashed tear line with notches, title, arrow; arrows, swipe and arrow keys; the centred ticket turns amber with its hint, the others show the title only; all have the same width so the scroll never jitters). The stage class is `.guide` (the pipeline strip already used `.stage`).
- **Texts** are in one table (`guide.STRINGS`) ready for the language slice; they follow the voice rule (second person, no first-person labels).
- **Tests:** the stage in both setup states, the nav with both pages, every clip present on disk, and the existing dashboard tests moved to `/dashboard`.
- **Deviations from §8.** The mascot's source sheets (about 25 MB) are in `.gitignore`: the repo keeps the script and the built sprites. The English-only constraint of slice 1 holds; the language switch comes in slice 2.

## 13. Slice 3: the setup conversation (built)

**Order change.** The author moved the language work (slices 2 and 6) to the end. New texts stay in English in `guide.STRINGS`, one key each, so the catalog slice only adds a column.

### 13.1 What the person sees

On `/`, when `Setup.criteria` is false (or any question is still pending, see 13.3), the stage keeps Seeker and the bubble, and under the bubble shows the **answer box** (one text field, *Send*, *Skip for now*) instead of the carousel. One question at a time, in the order of §4 (questions 2 to 10). Question 1 (the CV) is a link to Settings until slice 4. When no question is pending the stage is exactly today's (carousel, or the "missing CV" offer).

After each answer Seeker replies "Got it! …" with **chips** of what he understood (each chip has an ×; removing one rewrites that field without it), then asks the next question. After the last, he offers *Search for new jobs* (a button; nothing runs by itself).

### 13.2 Seeker's animation in the conversation (author's request)

| Moment | Clip | Notes |
|---|---|---|
| He asks a question | `talk` | loops while the bubble types out, then `idle` |
| The person is typing | `notes` | starts on the first `input` event; if no key for 1.5 s he goes back to `idle`; resumes if typing resumes |
| An answer is saved | `celebrate` | plays once and holds its last frame about 1.2 s, then the next question starts with `talk` |
| The answer cannot be read, or the save is rejected | `confused` | plays once, then `idle`; the bubble shows the reason and one example |

Only one clip plays at a time (the existing `play()` token cancels the older one). `prefers-reduced-motion`: a single still frame, text changes only. The bubble stays a live region so each reply is announced.

### 13.3 State

- Nothing about progress is stored apart from what the person skipped. A question is **pending** when its config field is at its default/empty value and it is not skipped, so setup is always derived from `config.yaml` (single source of truth) and Settings shows exactly what was saved.
- New table `app_state(key TEXT PRIMARY KEY, value TEXT)` (schema migration v7), holding `guide_answered` and `guide_skipped` (JSON lists of question keys) and `guide_active` (a round has started). "Answered" is remembered because an answer can equal the default ("remote", "none"). Later slices add `guide_language`.
- **When he asks:** while no role is set, and while a round (started by answering the roles) still has pending questions. Someone who already has roles in `config.yaml` is never interrogated; the stage shows the carousel.
- *Skip for now* adds the question to `guide_skipped`; skipped questions are asked again only when Seeker says "I still need to know…" at the end, or after the person clears the skip in Settings (not built: closing the browser keeps the skips until then).

### 13.4 Questions and parsers (rules only, no LLM)

| Key | Field | Accepts | Example |
|---|---|---|---|
| `titles` | `search.titles_include` | comma, semicolon, "and" or new-line separated list; trimmed, de-duplicated, case kept | "backend engineer, platform engineer" |
| `avoid` | `search.titles_exclude` | same; "none" / "no" saves an empty list and counts as answered | "intern, manager" |
| `seniority` | `search.seniority` | junior, mid, senior, lead (also "jr", "sr", "staff"→lead is **not** guessed: unknown words fail) | "senior or lead" |
| `mode` | `search.work_mode` | remote, hybrid, on-site/onsite | "remote or hybrid" |
| `where` | `search.locations_allowed` and `search.eligibility.can_work_in` | countries by name or ISO code from a built-in table; both fields get the same list | "Colombia, Spain" |
| `languages` | `search.languages` (replaces the mapping whole) | "<language> <level>" pairs, level A1–C2 or native, language by name or code; at least one pair | "English C1, Spanish native" |
| `pay` | `search.salary.min_usd` | number plus optional currency (code or name) plus optional period (year/month/week/day/hour, "a"/"per"); converted with `fx_rates_to_usd`, annualised (months ×12, weeks ×52, days ×260, hours ×2080); the reply shows the arithmetic | "4000 usd a month" → "4000 × 12 = 48 000 USD a year" |
| `keywords` | `search.keywords_include` | list as `titles` | "python, postgres, kafka" |
| `context` | `scoring.candidate_context` | stored exactly as typed, trimmed, up to 2 000 characters | free text |

An unreadable answer (unknown word, no number, currency without a rate, empty list where one is required) saves **nothing**, makes Seeker confused, and shows a short example. A value the config model rejects (bounds, enum) is shown with the model's own message.

### 13.5 Endpoints (same local-only checks as the rest of the UI)

- `POST /api/guide/answer {question, text}` → `{ok:true, saved:{field:value}, chips:[…], reply, next}` or `{ok:false, reason, example}`. The handler parses, validates through the **same writer as `POST /api/config`** (`config_edit`, so comments are kept, writes are atomic, `.bak` is kept), never calls the network or an LLM, and never touches the CV or paths.
- `POST /api/guide/chip {question, remove}` → same shape; rewrites the field without that chip.
- `POST /api/guide/skip {question}` → `{ok:true, next}`.
- State changes are POST with JSON only, like every other mutation (spec 09 §5).

### 13.6 Files

`guide.py` (question table, `pending`, state, `answer`/`chip`/`skip`/`resume`), `guide_parse.py` (the parsers as small pure functions), `web/app.py` (the three endpoints, stage context), `templates/stage.html` (answer box, chips), `static/seeker.js` (typing → notes, saved → celebrate, error → confused), `static/style.css` (answer box, chips; tokens only), `db` schema (the `app_state` table), `tests/test_guide.py`, additions to `tests/test_web.py`.

### 13.7 Tests

- Every parser with good and bad input, including the pay arithmetic for every period and a currency without a rate; a bad answer returns `ok:false` and leaves `config.yaml` byte-identical.
- Answers land in `config.yaml` with comments preserved and a `.bak`; Settings shows the same values; `search.languages` replaces the mapping whole.
- `pending()` is derived from config and skips; skipping does not write config; a complete setup shows the carousel.
- The stage shows the answer box and the current question when something is pending; the script contains the four clip mappings (talk, notes, celebrate, confused).
- No outbound request and no LLM call during a full conversation (a fake gateway that fails the test if used); foreign `Host`/`Origin` rejected on the new endpoints.
- Existing tests keep passing; `tests/test_css.py` rules hold (no literals, one declaration per selector).

### 13.8 Docs in the same change

README (Home bullet: the conversation), `DESIGN.md` (answer box, chips), `specs/08-roadmap.md` and the index, `specs/09-web-ui.md` (new endpoints), CHANGELOG.

### 13.9 Open points for the author

1. **Countries (decided):** places are kept as typed, with no table; the gates match them against the posting's own words.
2. **Skipping (decided):** every question but the roles can be skipped; skipped ones return only through *Answer what I skipped*.

## 14. Slice 4: the CV step (built)

### 14.1 What the person sees

After the last setup answer (or skipping the rest) Seeker asks for the CV: "Now I need your CV." The answer box becomes a **CV box**: a large text area (paste your LaTeX), a *Choose a .tex file* button that loads the file into the text area (read in the browser, no upload endpoint), *Send* and *I do not have one*. The stage swaps the boxes without reloading. The CV step shows only while there is no usable CV (`guide.has_cv` false) and it was not skipped, so an existing, valid `master.tex` is never replaced or asked about.

Opening lines follow the flow, not the first-visit hello (done): a person who returns later with only the CV missing gets "That's the search side done, Hunter! Now I need your CV."

### 14.2 What happens on *Send*

1. **Read it, rules only.** Size check (512 KB like Settings), not empty, then `latex.parse` (the same markers check as `cv check`). A problem is shown with its **line number** ("line 18: '% jh:item' needs an id") and the text area keeps what was typed; Seeker is confused.
2. **No markers.** A CV that parses but has no `% jh:section` is real LaTeX without markers. Seeker says so and offers **Add the markers for me**: `latex.propose_markers` (the code behind `cv init`, no AI) puts the proposal in the text area for review. Nothing is saved until *Send* again.
3. **Save.** Through the same writer as `POST /api/files/cv` (atomic, `.bak`, one-time `.orig`). Seeker celebrates and reports "N sections, M entries".
4. **Contact details.** `latex.sensitive_warnings` (the `cv check` warning) is shown after saving, with the item ids and a link to edit them in Settings; marked text is what reaches the AI, so he says so.
5. **Compile.** The configured LaTeX engine compiles the CV (`doctor.compile_tex`, the same check as `cv check`) while Seeker *thinks* (the `think` clip). A failure or a missing engine is shown with the engine's first error line and the exact command to run; it never undoes the save.

*I do not have one* adds `cv` to the skipped list and says that the importer (spec 16, not built) will cover it, with the `jobhunter cv init` command meanwhile; the stage then shows today's "set it up" offer.

### 14.3 Seeker's animation

Same four moods as the questions, plus one: `talk` while he asks, `notes` while the person types or pastes, `think` while the compile runs, `celebrate` when saved, `confused` on a problem. Reduced motion: still frame.

### 14.4 Endpoints (JSON POST, local-only, like the rest)

- `POST /api/guide/cv {content}` → `{ok:true, sections, entries, warnings, compile:{ok, detail}}` or `{ok:false, reason, line?, markers:false?}`.
- `POST /api/guide/cvpropose {content}` → `{ok:true, content}` (the proposal, not saved).
- The CV text is never logged, never sent to a model, and the CV path is the configured one only (no path from the request).

### 14.5 Files

`guide.py` (a `cv` question kind, `answer_cv`, `propose_cv`; `pending` includes it while `has_cv` is false), `web/app.py` (two routes), `stage.html` (the CV box), `seeker.js` (box swap, file picker, the clips), `style.css` (tokens only), `tests/test_guide.py`.

### 14.6 Tests

- A valid CV is saved, `.bak` kept, `has_cv` true, `Setup.done` true and the stage shows the carousel; the response counts sections and entries.
- A broken CV returns the parser's line number and writes nothing (file unchanged); an empty one and one over 512 KB are refused.
- Plain LaTeX with no markers returns `markers:false`; `cvpropose` returns a proposal that parses with sections, and does not touch the file.
- Contact details in a marked item come back as warnings and the CV is still saved.
- The compile is run through a fake (no real LaTeX in tests): success, failure and missing engine are all reported and none undoes the save.
- *I do not have one* skips `cv` without writing; a valid CV already on disk is never asked about; no model call and no outbound request during the whole step.

### 14.7 Docs in the same change

README (Home bullet), `DESIGN.md` (CV box), roadmap, `specs/09-web-ui.md` (endpoints), CHANGELOG.

### 14.8 Open points for the author

1. **Contact details (decided):** warn after saving, not before.
2. **Compile (decided):** non-blocking, because a person without LaTeX installed can still use the rest of the app. The result is shown with a *Continue* button when there is something to read, and the page continues by itself when everything is fine.
3. **Built as specified,** with one addition: an error never locks the box, so the next try can be sent while Seeker is still confused. A returning person whose only gap is the CV gets just the CV question, never the criteria questions.

## 15. Slice 2: language infrastructure (built)

Goal: an `ES | EN` switch that works on every page, English by default, with the stage, the top bar and everything Seeker says translated. The remaining pages are slice 6, one page at a time on top of this.

### 15.1 What the person sees

A small **ES | EN** control (two buttons, the active one marked) next to the theme toggle in the top bar, and in the corner of the stage where the top bar is reduced to the theme toggle. Choosing a language reloads the page in it. The choice is remembered by the browser. Until slice 6 a page that is not translated yet shows its English text in a Spanish session; the switch never breaks a page.

### 15.2 How it works

- **Catalogs.** `src/jobhunter/web/i18n/en.json` and `es.json`: flat `"area.name": "text"` maps, `{name}` placeholders, no logic. English is the source and the fallback: a key missing in Spanish renders the English text, never the raw key.
- **Language of a request.** The cookie `jh_lang` (`en` or `es`; anything else is ignored); default `en`. The cookie holds only that, is set by the page's script (`SameSite=Lax`, one year, no server endpoint) and never leaves the machine.
- **Templates.** A `t("key", name=value)` Jinja global bound to the request's language; `<html lang>` follows it.
- **Scripts.** The page embeds the strings its script needs as one JSON block (`<script type="application/json" id="i18n">`), read by `window.t(key, vars)` (a few lines in a shared script). No fetch, no CDN.
- **Server-side texts.** `guide.STRINGS`, the option labels, the questions with their examples, the parsers' replies and errors (`Unreadable` carries a key and values instead of an English sentence), the CV step messages and `FLAG_LABELS`-style tables that the stage uses move to the catalogs and are rendered with the request's language.
- **Spanish input is already understood.** The parsers accept Spanish words regardless of the UI language (*remoto, híbrido, presencial, español, nativo*, "4000 usd al mes" is added with the periods *mes, semana, día, hora, año*).
- **Not translated, by design.** Posting text, company names, the AI's reasons and the prompts (data, not interface), config keys, file paths and command names.
- **Voice of the Spanish text.** Second person, informal *tú* (the same rule as the English text: no first-person labels), Seeker calls the person *Hunter* in both languages. Neutral Latin-American Spanish.

### 15.3 Tests

- Both catalogs have exactly the same keys and the same `{placeholders}` for each key; no empty text.
- Every key used by a template, `app.py`, `guide.py` or a script exists in the English catalog (a scan of `t("…")` literals).
- Default is English; the cookie switches the stage, the top bar and Seeker's questions to Spanish; `<html lang>` follows; a bad cookie value falls back to English.
- A key missing in Spanish renders English (tested with a temporary catalog), and no page renders a raw key such as `guide.greet` in either language.
- The parsers still return the same config updates in both languages, and their errors are rendered in the request's language; Spanish words are accepted with an English UI and the other way round.
- Existing tests keep passing in English (nothing changes for someone who never touches the switch).

### 15.4 Files

`i18n.py` (loading, lookup, fallback, language from cookie), `web/i18n/{en,es}.json`, `web/app.py` (the `t` global and `lang` in `render`), `templates/base.html` and `stage.html`, `static/i18n.js` plus `seeker.js`, `guide.py` and `guide_parse.py` (keys instead of sentences), `tests/test_i18n.py`.

### 15.5 Docs in the same change

README (the language switch and what is translated), `DESIGN.md` (the switch control), roadmap, `specs/09-web-ui.md`, CHANGELOG.

### 15.6 Open points for the author

1. **Register (decided):** informal *tú*.
2. **Where it is remembered (decided):** only the browser cookie; nothing in `config.yaml` or the database.
3. **Pages not yet translated (decided):** keep their English text in a Spanish session until slice 6.

### 15.7 What was built, and where it differs

- `i18n.py`, `web/i18n/{en,es}.json` (150 keys), `static/i18n.js` (`window.t`, the ES | EN buttons), the `t` global and `lang` for every page, errors included (a Jinja context processor).
- Translated: the top bar, the stage, Seeker's greetings, the ten questions with their examples, the options, the parsers' replies and errors, the chips (language names and levels, work modes, seniority), the CV step messages and the script texts, including the theme toggle's labels.
- Chips are now `{label, value}`: the label is shown in the page language and the value is what is stored and what *remove* sends, so removing a chip works in either language.
- **Still in English on purpose:** the marker errors of `latex.parse` (shared with the CLI and they quote `% jh:` markers), the contact-detail warnings of `latex.sensitive_warnings`, the LaTeX engine's own output and the config model's field errors. They belong to slice 6 if they are wanted in Spanish.
- Also fixed on the way: the CV hint was captured at load, so the box showed the wrong hint after the questions turned into the CV step.

## 16. Slice 6: the rest of the interface in Spanish (built)

Done in one pass at the author's request (no per-page review), by area: the backend labels and messages (`web/i18n/*/py.json`, `web/localize.py`), the dashboard and shared partials (`dash.json`), the main pages and Settings (`pages.json`), and the browser script (`js_app.json`). The catalogs are now `en.json`/`es.json` plus one fragment per area in `web/i18n/en/` and `web/i18n/es/`; `i18n.catalog` merges them.

- **Macros and filters.** Macros imported without context cannot see the page's `t`, so `t` is also a Jinja global that reads the request language from a context variable set by the same context processor that supplies `lang`.
- **Placeholders** may not be called `lang` or `key` (they would override the translator's own parameters); a test guards it.
- **Stays in English on purpose:** posting text, company names, the AI's reasons and prompts, config keys and commands, the detail part of a stored filter reason (`title matches none of the wanted ...`), pydantic's field messages, the CLI log lines of runs and the LaTeX engine's output.
- **Tests:** `test_i18n.py` (parity, usage, cookie, no raw keys), `test_i18n_py.py`, `test_i18n_dash.py`, `test_i18n_pages.py`, `test_i18n_js.py`.

## 17. Stage frame and no logo (built)

At the author's request, from a reference design, the stage keeps its content but gets (1) a **light top bar** with five pages as pills (Home, Search, Matches, Applications, Settings; the wordmark alone on the left, language switch and theme toggle on the right; no user chip) and (2) a **footer** "Job Hunter by Valentina Varela" with GitHub and LinkedIn icons. The other pages keep the navy bar.

**No logo anywhere.** Seeker's face is not a logo, and the magnifying-glass mark that replaced it was dropped too: the top bars show only the "Job Hunter" wordmark, the dock and the empty states carry no mascot (empty states use a neutral round icon), and the browser tab uses a "JH" monogram drawn by `scripts/build_icons.py`.

**Decoration tried and dropped.** Pale jungle leaves behind the stage (vines from the top, cut leaves from the bottom corners) were drafted twice and the author did not like them; they are not in the app.

The author's links are one constant (`AUTHOR` in `web/app.py`); a link with an empty address is not drawn. Both GitHub and LinkedIn are set.
