# 28 — Minimal, guided pages: Seeker as a companion, starting with Matches

**Status:** IN PROGRESS (built: companion mode, Matches, the posting page, Applications, Documents, Search and Settings)

Continues [27](27-guided-hunter.md). The stage (Home) became quiet and guided; this spec takes the rest of the app the same way, **one page at a time**, starting with **Matches** (`/jobs`). The reference is a calm grid of cards under a short title (author's mock).

## 1. Seeker is a companion outside Home

While the person is not on Home, Seeker **walks to the bottom-left corner and sits**, reading a map on a stump (the `sit` sheet the author added: 12 frames). He goes back to the middle of the stage only when the person returns to Home (the *Home* link or the *Job Hunter* wordmark).

- **Sprite.** `scripts/build_sprites.py` gets the `sit` sheet (12 frames, same canvas and baseline rules). Clips: `sit-down` (frames 1 to 4: he opens the map), `sit` (frames 5 to 10, a slow loop: reading), `sit-up` (frames 11 and 12: he folds the map). The stump is part of the art, so the sitting canvas is its own size; the script keeps it feet-aligned inside the common manifest.
- **Placement.** A fixed, small figure (about 130 px) at the bottom-left, behind dialogs and the run dock, never covering content (the page gets bottom padding while he is there). Decorative: `aria-hidden`, no focus.
- **Walking between pages.** Built with `sessionStorage` and a CSS transform, not the View Transitions API (it works in every browser): the stage records that he was there, and the next page starts him at the stage position (large) and walks him to the corner while the `walk` clip plays, flipped to face left; then `sit-down`. Between two non-Home pages he is already sitting (no walk, only the slow reading loop). Back to Home he plays `sit-up`, walks to the middle (right-facing) and the stage then continues with its greeting without a second walk-in.
- **Reduced motion.** One still sitting frame, no walking, no sway.
- **A word from him.** Next to the figure a small speech bubble can carry **one contextual line and at most one action** per page (§3). It is the only place where the page "talks".

## 2. The light frame for redesigned pages

Redesigned pages use the stage's frame: the **light top bar** (wordmark; Home, Search, Matches, Applications, Settings; language switch; theme toggle) and the **footer** (Job Hunter by Valentina Varela, GitHub, LinkedIn). Pages not yet redesigned keep today's navy bar until their turn, so nothing is half-converted. Search maps to the Actions page for now.

## 3. Matches, redesigned

### 3.1 What stays on the page

| Today | Decision |
|---|---|
| Title and one-line count ("N roles worth a look") | **Stays**, shorter: a title and one quiet sentence |
| Tabs (Best matches, All evaluated, Applied, Filtered out, Favorites) | **Pills at the top right** like the reference: **Best** (default), **All scored**, **Saved** (favorites), each with its count. *Applied* and *Filtered out* move to a small **Other views** menu (they are records, not the daily work) |
| Filter bar (search, score, sort, source, posted, mode) | One **Filters** button that opens a panel with all of them (they still apply as you choose and live in the address). Active filters show as removable chips only when something is set |
| Top board (5 best, build packages, fill, below-threshold callout, hints) | The **grid itself is the board**: the best N you have not dismissed, same rule as today. Its explanatory texts and buttons become Seeker's line (below) |
| Card: avatar, star, title, company · source, location chip, mode chip, pay chip, status badge, stage chip, flags, verdict, reason, "verify N", score ring, package button, ⋯ menu | See 3.2 |
| "Add a posting" and "Search for new jobs" buttons | Two quiet text links under the grid and in Seeker's menu; not buttons in the header |
| Count lines, pager | A single "Show more" at the end of the grid (same pages underneath) |

### 3.2 The card

Two columns on a laptop, one on a phone. Each card, top to bottom:

1. **Title** (link to the posting) and, top right, the **score as a pill** (`91 match`; amber text on a soft amber pill when above your threshold, neutral grey below it, replacing the ring).
2. **Company · location** (the work mode only when the location does not say it; the source name only on the posting page).
3. **Why it fits**, one sentence, two lines at most (the AI's reason; the verdict word is dropped here, it is on the posting page).
4. A thin divider, then **pay** on the left (when published) and on the right **Save / Saved** and the one filled button **Review role →** (the posting page, where the package, notes and interviews are).

What the card shows only when it applies, as a single small line under the reason (never several chips): *Check eligibility*, *Check language*, *Verify N claims*, *Manual*, *Closed*, *Blocked company*, the application stage, and on *Filtered out* the plain-words reason. The ⋯ menu stays, quiet, with **Build package / View package**, **Mark as applied** and **Not for me** (so no function is lost, only moved). *Mark as applied* and *Not for me* keep their Undo and the board refill.

### 3.3 Seeker's line on Matches

One sentence and at most one button, chosen by the page state, replacing today's notices:

- documents missing for some of the best: "3 of your best have no documents yet." → **Build 3 packages**;
- fewer scored than the target: "Only 3 of 5 are scored." → **Score 4 more** (the free pre-rank, capped by the call limit, as today);
- nothing left: "That's everything I have. Want me to look for more?" → **Search for new jobs**;
- some below your threshold: "The last 2 are below your minimum score." (no button);
- otherwise silent.

Nothing runs by itself: every action is the person's click, as everywhere.

### 3.4 Empty and error states

One centred sentence and one button, in Seeker's voice, not a bordered card.

### 3.5 Added after review

- **After a search, only what is new.** The Search screen sends you to `/jobs?status=best&new=<start of the search>`: only postings first fetched since that moment (`jobs.fetched_at`), with a removable chip *New from your last search*; the best-matches board is off in that view (it would bring the old ones back). Nothing new → "Nothing new this time" and a button to all your matches.
- **Filtered out:** the reason is a highlighted block on the card (an amber-tint strip with the tag *Filtered out*, the rule in plain words in bold and the detail from the posting) and one compact dropdown *Why they were filtered out* — All, Pay, Location, Seniority, Not remote, Role, Excluded words, Technologies, Dealbreakers, Work rights, Language, Too old, Blocked company — each with its count; choosing one refreshes the list in place (`?reason=<rule>`).
- **The Filters button is gone** (it was unclear). Search, score, sort, source, posted and mode no longer have controls; they still work as address parameters, are kept in hidden fields so chips can clear them, and show as removable chips when set.
- The header no longer says "N postings in this view".

## 4. Unchanged

Matching, scoring, filtering and ranking logic; the URLs and query parameters (`status`, `q`, `min_score`, `sort`, `source`, `fresh`, `mode`, `page`); the endpoints; favorites, the block list, *Not for me* reasons; every action keeps working with the keyboard and a screen reader (the pills are links with `aria-current`, the filter panel is a labelled dialog, the grid is a list).

## 5. Slices

1. **Companion mode.** The `sit` sprite and clips, the fixed figure, the walk between pages, the light frame as a base template other pages can opt into. Tested on Matches and one other page.
2. **Matches.** The new header, pills, filters panel, card grid, Seeker's line, empty states; both languages.
3. Next pages in the author's order (Applications, Documents, Search, the posting page, then Settings; the Dashboard is removed), each with its own short spec section.

## 6. Tests

- The sit sheet yields the expected frames and the three clips exist (like the other clips).
- On a non-Home page the figure exists, is `aria-hidden`, and the page has bottom padding for it; on Home it does not exist.
- Matches renders the pills with counts and `aria-current`, the Filters button, the cards with the score pill and `Review role`, and every old query parameter still filters.
- Everything the old card could do is reachable: build and view package, mark applied, not for me (with Undo), save, open the posting.
- Seeker's line picks the right sentence for each state (missing documents, fewer scored than target, nothing left, below threshold, silent) and its button runs the same command as before.
- Spanish and English; no raw keys; reduced motion renders one still frame; CSS rules (tokens only, one declaration per selector); no outbound request.

## 7. Open points for the author

1. **Other views:** are *Applied* and *Filtered out* fine inside an "Other views" menu, or do you want them as pills too?
2. **Search link:** the light bar's *Search* opens the Search screen (§12).
3. **Seeker's line** wording and placement (a bubble beside him in the corner) as in 3.3.
4. **Score pill** replacing the ring on cards (the ring stays on the posting page).
5. **Order** of the next pages after Matches.

## 8. What was built (slices 1 and 2)

- **Sprites.** `sit` sheet → clips `sit-down` (2.5 fps), `sit` (1.2 fps, deliberately slow) and `sit-up` (2.5 fps); frame rates may be fractional. The sheet's colours are left as drawn.
- **Light frame.** The stage's top bar and footer are the `light-frame` body class plus the `_footer.html` partial; a page opts in with `{% block body_class %}light-frame{% endblock %}` and passes `nav=LIGHT_NAV`. Pages without it keep the navy bar.
- **Companion.** `static/companion.js` and the `companion` block in `base.html` (the stage empties it). The figure is `aria-hidden`; the page gets bottom padding while he is there. A page fills `companion_say` with one line and at most one button.
- **Matches.** `templates/jobs.html` and `_match.html`: pills, **Other views** menu, a **Filters** popover that holds the same form as before (so live filtering, chips and the query parameters are unchanged), the card grid (the board first, then the rest; id `top-board` is the grid when the board applies), Seeker's line in priority order (documents missing, fewer scored than the target, nothing left, below threshold), a quiet empty state and the old pager. The grid is at most 84rem wide and keeps 13rem free on each side so the corner companion never covers a card on wide screens.
- **Changes from §3 as written.** The favourite note and every applicable note share one line under the reason; the per-card package button is only in the ⋯ menu.

## 9. The posting page (`/jobs/<id>`), built

Where *Review role* lands. Same frame as Matches (light bar, footer, Seeker in the corner), **one centred column** and no right rail.

- **Header:** a back link to Matches, the title, company · location · mode, one quiet line (pay, posted date, source, status and the few badges that apply) and the **score ring** with the threshold on the right.
- **Action bar** (replaces the rail): the page's **one primary** by state (*Score this posting*, *Build package*, or *Open posting to apply*), then *Open posting*, *Mark as applied* (until you have applied), **Save / Saved** and a ⋯ menu (*Build package* after applying, *Block this company*, *Not for me*).
- **Why it matches:** verdict and reason, what matches your profile, the gaps, the things to verify, the model and date. It also carries the checks that used to live under *Your criteria*, only when there is something to say: the rule that rejected a filtered posting, the *Check eligibility* / *Check language* chips with the quoted sentence and the reminder that silence is never read as eligible.
- **Application package:** only when one exists (files, checks, the recruiter message with *Copy*, *Rebuild*, *Delete*). With none, the action bar's primary builds it and Seeker says "No documents for this one yet."
- **Your application:** only once you have applied (stage, dates, notes, interviews with the same controls as before). Before that, *Mark as applied* is a button in the action bar.
- **Favorite note** appears next to the action bar when the posting is saved.
- **Posting text** closes the page.
- **Seeker's line:** "No documents for this one yet." / "Documents are ready. Apply on the company site, then mark it here." / "Add notes and interviews as this one moves." No buttons: the action bar has them.
- **Removed:** the *Your criteria* card (pass or reject badge, the live-check note) and the *History* table of status changes (the events stay in the database), and the rail with its three cards.

## 10. Applications (`/pipeline`), built

The five-column kanban becomes the same calm card grid as Matches.

- **Pills:** *In play* (default: Applied, Screening, Interviewing, Offer), *Ready to apply* (postings with a package that you have not marked) and *Closed* (accepted, rejected, withdrawn, ghosted), through `?view=play|ready|closed`.
- **Cards:** title, score pill, company · location, one quiet line ("applied 5 days ago", the next pending interview with its date, the number of interviews), the stage control and **Review role →**. In play they sit under one small heading per stage that has cards, so the pipeline order is still readable top to bottom. Moving a card keeps its Undo and the status sync; the stage control is the only way to move a card (no drag and drop existed).
- **Ready to apply:** the same card with *Mark as applied* in place of the stage control.
- **Seeker's line:** the next pending interview ("Next interview: technical at Lumen Health."), else the applications quiet for 7 days ("1 application has had no update for a week. Time to follow up?"), else the number of packages waiting to be applied.
- **Empty states:** one sentence each, no card.
- **Gone:** the five columns, the collapsed closed group (it is the *Closed* pill) and the page's pipeline strip.

## 11. Documents (`/packages`), built

The list of package sections becomes the same card grid.

- **Header:** "Your documents" and one sentence ("2 packages, ready to open. 1 to look at before you send.", the second part only when something needs review).
- **Card:** title (link to the posting) and a pill (*Checks passed* amber, *Needs review* grey); company · built date; the review problems in one short line when there are any; the score and, on the right, the **CV** and **Cover letter** PDFs as the two dark pills; a ⋯ menu with *Review role*, the other files (`.tex`, `notes.md`, `recruiter_message.md`, `meta.json`) and **Delete package** (same confirmation as before).
- **Seeker's line:** packages that need a review first; otherwise, when best matches have no documents, how many and a *Build them* button (the same run as the empty state).
- **Order:** two groups, **Needs review** first (the critical ones), then **Ready to send**, each newest first; the group headings only appear when there is something to review.
- **Empty state:** one sentence and *Build packages*.
- **Gone:** the pipeline strip on this page and the per-card ring and avatar.
- The footer text moves right on every page with the corner companion so Seeker never covers it.

### 11.1 Deleting documents you no longer need

- **Select and delete.** A *Select* pill in the header turns on checkboxes on the cards and, in its place, a row of controls (*N selected*, *Select all*, **Delete selected**, *Done*). Deleting asks once and runs `POST /api/packages/delete {job_ids}` (up to 500 postings; the same folder-safe deletion as the single *Delete package*: only folders inside `out/`, the application records stay).
- **Closed applications.** Cards of applications that are rejected, withdrawn or ghosted say *Application closed*, and Seeker offers one button, *Delete*, for all of them ("3 packages belong to closed applications."), after the usual confirmation. An accepted offer keeps its documents.
- **Automatic, opt-in.** `tailoring.delete_closed_packages` (default `false`, in Settings under AI and documents as *When an application closes*): when on, moving an application to rejected, withdrawn or ghosted deletes its package in the same request (`package_deleted` in the response). Files are never deleted without this setting or a click; an Undo of the stage change does not bring the files back (the setting says so).

## 12. Search (`/search`), built; the Actions page is gone

**One screen for the whole find step.** Every *Search* button and link (the light bar, Home's option, Matches' footer and Seeker's line, the Dashboard) opens `/search?start=1` and the search starts there. The old Actions page (`/run`) is removed (it redirects to `/search`); its commands stay in the CLI and the API.

- **What a search does:** the run `find` = `jobhunter run --stage find`: fetch every source, filter with your criteria, score what passes against your CV. **No packages**: building them belongs to Matches and the posting page. The scoring is skipped, with the reason shown, when there is no CV.
- **The scene:** the jungle illustration (`design/jungle.jpeg`, compressed to `static/img/jungle.webp` by `scripts/build_jungle.py`) in a rounded 16:9 card; Seeker in the clearing playing the `search` clip (binoculars); company bubbles (initials and name) appear and fade around him at 13 fixed spots, at most 8 at a time, one every ~0.4 s, so a burst of results is shown at a steady pace. A progress bar fills while sources answer and becomes indeterminate while the AI scores.
- **Texts follow the phase:** "Looking through the jungle…" with *N of M sources · K postings seen*, then "Keeping what fits you…", then "Reading the best ones against your CV…", then "Hunt finished!" with *40 new · 14 fit your criteria · 14 scored* and Seeker celebrating; a failure shows "The hunt hit a snag" with the error line and Seeker confused.
- **At the end:** "Hunt finished!" with the summary under it while Seeker celebrates, and after about two seconds the screen goes to **See your matches** (`/jobs?status=best`) by itself: no option tickets. Only a failure stays on the screen, with *Search again* and *Back home*.
- **Live data, no new channel:** the web runner starts the CLI with `JH_EVENTS=1` and the CLI prints one `@jh {json}` line per event (the plan, each source as it answers with up to 5 company names, the filter and score phases with the companies waiting to be scored). `pipeline.fetch_stage` takes an optional `on_source` callback, called as each source answers and never allowed to break the fetch. The screen polls `/api/runs/{id}?since=` like the dock did. `GET /api/runs/active` lets a second visit (or a second tab) join a search that is already running (the 409 case). The dock does not open on this page.
- **Company bubbles show initials, not logos:** logos would mean outside requests, which the app never makes. They could become an opt-in later.
- **Pace:** Seeker's clips on this screen play at about half speed (a 1.9× frame time), so the scene feels calm.
- **Reduced motion:** no bubbles and a still Seeker; the texts and bar still tell the story.
- **Gone with the Actions page:** the run cards and options (dry run, only some postings, limit, force), the recent runs table and the "uses AI" notes. `run --stage find|search|score|tailor|all`, `refilter`, `companies check|discover`, `cv check`, `doctor` and `stats` are unchanged on the command line.

## 13. Settings, and the Dashboard is gone

- **Dashboard removed.** The summary page with the pipeline numbers (`/dashboard`, the "Panel") no longer exists: the route redirects to Home (307), the pipeline strip is gone from every page and Seeker's menu has five options. What it showed lives elsewhere: next steps in Seeker's lines, scores and reasons in Matches, stages in Applications.
- **Settings in the light frame.** Same top bar and footer as the other pages, a short title, the side menu kept.
- **Less coarse, same fields.** Each section is a few grouped panels with a quiet heading, laid out in two columns on wide screens and one on small ones; long explanations become hints that appear on hover or focus.
- **Save pill.** A floating **Save** pill (with **Save & re-filter**) shows only while something is unsaved; invalid values are reported on their tab.
