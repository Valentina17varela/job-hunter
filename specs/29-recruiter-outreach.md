# 29 — Recruiter outreach: public contacts and cold-email drafts

**Status:** PLANNED (approved by the author, not started)

## 1. Problem

Applying through the form is the slowest way to get noticed. A short, specific message to the recruiter or to someone on the hiring team often gets an answer when the form does not. Today the package only has `recruiter_message.md`: one LLM field of at most 80 words (`tailoring.py`, rule 3), written in the same call as the letter, with no name, no reason to write to *this* person and no ask beyond "let's talk". It reads as generic, and the tool gives no help finding who to send it to.

## 2. Goal

For a posting that matches, on demand:

1. **Find public contacts** for the company: a recruiter or talent contact, the hiring manager or someone on the team the role belongs to. Each contact shows **where it was found**, so the person can judge it. Nothing is guessed.
2. **Draft a cold email** for a chosen contact, in **two versions**: a **short** one and a **detailed** one. Both have a subject line, address the contact by name, give one concrete reason for this company and this role, use one or two proven results from the CV that match what the team needs, and make a single clear ask. The detailed version adds context: a second result, what the person noticed about the company's product or problem, and availability.
3. **The person sends it.** The tool copies it or opens the mail client with the draft; it never sends anything.

The two versions **replace** `recruiter_message` entirely: the schema field, the prompt rule and `recruiter_message.md` are removed (existing packages keep their old file untouched).

### 2.1 Which postings

- By default only **matches**: postings at or above `scoring.score_threshold`.
- The person can also pick **any posting** by hand from its page.

### 2.2 Where contacts come from

Only public pages, one posting at a time:

- the posting text itself (a named recruiter, a published address);
- the company's own site: team, about, contact and careers pages;
- public pages of the company's repositories.

Not LinkedIn, Indeed or Glassdoor, and nothing behind a login or a bot challenge.

**E-mail addresses: only addresses that are published.** A pattern such as `name@company.com` is never suggested, even as a guess.

**The company's domain** is taken from the posting's link when it is not an ATS host (Greenhouse, Lever, Ashby, Workable, Recruitee, SmartRecruiters and the aggregators); otherwise from a link to the company's own site inside the posting text. If neither exists the search stops and the person gets no contacts.

**Reading a page:** one LLM call per company, over the text of the public page only. A name, title or address is accepted only if it appears **literally** in that page's text; anything else is discarded. The call counts against the per-run AI call cap (`max_llm_calls_per_run`) like any other.

### 2.3 When there is no public contact

The two versions are still written, with a neutral greeting ("Hello team"), and the page says *No public contact found*. The draft is never blocked by a missing contact.

### 2.4 Tone and language

One tone, **formal but charming**: polite and professional, with a human touch and a little personality, no slang and no flattery. The language is the posting's, like the letter.

### 2.5 Tracking

Nothing is recorded about sending: no note on the application, no stage change, no reminder, no follow-up (roadmap decision 4).

## 3. Principles and safety

- **Manual only, one posting at a time**: no bulk search for contacts, no background run, no sequences or automatic follow-ups.
- **Never sends** and never connects to a mailbox.
- **Public information only**, found where the company or the person published it. No login, no bypassing bot protection, no scraping of LinkedIn, Indeed or Glassdoor (`CONTRIBUTING.md`). The existing HTTP client and its rate limits are used; `robots.txt` is respected.
- **No invented facts**: the drafts use only CV facts (same verification as the letter) and facts from the posting or the company's public pages. A name, title or address that was not found is never made up.
- **Untrusted text**: posting and web-page text goes in the data part of the prompt, never in the instruction part (spec 26 slice 5).
- **Privacy**: contacts and drafts live only in the local database and the package folder; the LLM receives only the fields it needs and no contact details of the person that are not in the CV block.

## 4. Data and interfaces

- Tables `outreach_contacts(id, job_id, name, title, email, source_url, created_at)` and `outreach_drafts(id, job_id, contact_id nullable, version short|detailed, subject, body, review_flag, model, created_at)`; a new entry in `MIGRATIONS` (`db.py`).
- Module `outreach.py` (finder and drafts); the finder and the draft are separate steps, so a draft can be regenerated without fetching pages again.
- Posting page and package: an *Outreach* section with the contacts (each with its source link), a contact picker, the two versions side by side, *Copy* and *Open in mail app* (`mailto:` with subject and body), and *Delete*. Seeker offers it on matches; it never runs by itself.
- CLI: `jobhunter outreach JOB_ID [--contact ID]` prints contacts and the two versions.
- Run-whitelist entry for the UI runner. All texts exist in English and Spanish (spec 27 §15).

## 5. Tests

- A contact is only stored and shown with its source; a name or address that does not appear literally in the page text is discarded.
- No address is ever built from a pattern.
- A draft containing a number, employer or technology not in the CV or the posting is flagged REVIEW (still shown).
- Both versions exist for every draft; the short one stays within its length bound and both have a subject.
- The greeting uses the contact's name when known and a neutral one otherwise; a posting with no contact still gets both versions.
- Domain resolution: ATS and aggregator links are not taken as the company's site; a link inside the posting text is.
- No fetch outside the allowed pages; a login wall, bot challenge or `robots.txt` block ends that search cleanly.
- The finder call counts against `max_llm_calls_per_run`; nothing runs without a button press or CLI command; nothing is ever sent.
- A match is the default; a below-threshold posting works when picked by hand.
- `recruiter_message` is gone from the schema, the prompt and new packages; old packages still open.

## 6. Tasks

- [ ] Migration (`db.py`): `outreach_contacts`, `outreach_drafts`.
- [ ] `robots.txt` check for the pages the finder fetches (the HTTP client does not have one today).
- [ ] `outreach.py`: domain resolution, page fetch, contact extraction with the literal-text check.
- [ ] Draft prompt (two versions, tone), verification, storage.
- [ ] Remove `recruiter_message` from `tailoring.py` (schema, prompt, file) and `demo.py`.
- [ ] API, `outreach` CLI, run-whitelist entry.
- [ ] UI: Outreach section on the posting page and package; Spanish and English texts.
- [ ] README, `docs/`, spec 06 and 09, roadmap and this spec marked done.

## 7. Acceptance criteria

- [ ] Every contact shown has a visible source, and its name and address appear in that page.
- [ ] No address is invented or pattern-guessed.
- [ ] Each draft comes in a short and a detailed version, in the posting's language, with a subject and the formal-but-charming tone.
- [ ] A posting without public contacts still produces both versions with a neutral greeting.
- [ ] The person always sends the message; the tool has no send path and records nothing about it.
- [ ] `recruiter_message` no longer exists in new packages.
- [ ] `uv run pytest -q`, ruff and `scripts/check_docs.py` pass.
