# Source permissions and limitations

The rules for which sources this app may collect from, what each source's
terms require in return, and how often each may be checked. Full evidence
for every verdict — robots.txt, terms quotes, API/RSS docs — is in
[`docs/source-inventory.md`](source-inventory.md). This file is the
short, actionable version of it.

## The rule

A source is collected **only** if its verdict is **Authorized** or **Public
access permitted**. Everything else stays disabled in the Source table until
its status changes. That a listing is publicly visible is never, by itself,
permission.

The guard is enforced in three places, not just the UI: the `Source` model
(`is_enabled` can never be true for a non-collectable source), the source
registry (it refuses to return a scraper), and the base scraper (it checks
the Source row before collecting).

## Verdicts at a glance

| Source | Verdict | Why, in one line | Method |
| --- | --- | --- | --- |
| Merojob | **Prohibited** | Terms explicitly ban scraping and bots | Do not collect |
| JobsNepal | **Permission required** | Licence is personal viewing/printing only | Ask first (info@jobsnepal.com) |
| Kumari Job | **Prohibited** | Terms ban scraping, harvesting, extraction | Do not collect |
| InternSathi | **Permission required** | robots.txt disallows the main listing; no terms page to grant permission | Ask first (info@internsathi.com) |
| F3 Jobs | **Public access permitted** | robots.txt allows all crawling; no terms page found (see caveat) | Public pages, gentle crawl |
| LinkedIn Jobs | **Prohibited** | robots.txt + User Agreement ban automated access; jobs API is inbound-only | Do not collect |
| Indeed | **Prohibited** | Terms §D.21 bans bots/scrapers; APIs are partner-only, inbound | Do not collect |
| Glassdoor | **Prohibited** | Terms ban scraping without written permission; developer page is gone (404) | Do not collect |
| Wellfound | **Prohibited** | Terms ban harvesting/scraping; robots.txt disallows `/search` and `/_jobs/` | Do not collect |
| Remote OK | **Authorized** | Official public JSON API; terms grant use for a follow link-back | Official API |
| We Work Remotely | **Authorized** | Official public RSS; "anyone can use the feed" with attribution | Official RSS |
| Himalayas | **Authorized** | Official free public JSON API; "show the jobs on your own job board without asking us first" | Official API |
| Jobicy | **Authorized** | Official public API + RSS; fair-use terms allow use without individual permission | Official API |
| Working Nomads | **Public access permitted** | robots.txt allows all crawling; JSON endpoint reported working (see caveat) | Re-verify endpoint first |
| Remotive | **Authorized** | Official public API; legal notice grants sharing with link-back + credit | Official API |
| Internshala | **Prohibited** | Terms ban data mining/extraction; robots.txt disallows listing paths | Do not collect |

**Collectable now: 7** — 5 Authorized (Remote OK, We Work Remotely,
Himalayas, Jobicy, Remotive) + 2 Public access permitted (F3 Jobs,
Working Nomads). **Live in the app today: 1** — Himalayas.

**Caveats to respect:** F3 Jobs has no terms page at all, so its verdict
rests on robots.txt alone — confirming with the site owners is still
advisable. Working Nomads' JSON endpoint was not re-verified first-hand
(the fetcher hit its own rate limit); re-check it live before building on
it. Re-check both before relying on them.

## Attribution — a licence condition, not a courtesy

For the five Authorized sources, showing credit is part of the permission.
The scraper for each source declares its `attribution` and
`attribution_url`; the Job Details page and the API responses carry it.

| Source | What its terms require |
| --- | --- |
| Remote OK | Link back (with `follow`, **without** `nofollow`) to the Remote OK URL and mention Remote OK as the source. No link-back = API access suspended. |
| We Work Remotely | Attribute the links back to We Work Remotely. |
| Himalayas | Use the API's `applicationLink` for every Apply action; show visible Himalayas credit with a link back. Do **not** pass jobs on to other job boards/aggregators/Google Jobs/LinkedIn. Use the API only — job pages are protected against automated traffic. |
| Jobicy | Clearly credit Jobicy as the original source and keep apply links pointing to the original Jobicy URL. |
| Remotive | Link back to the Remotive URL and mention Remotive as the source. Do **not** submit Remotive jobs to third-party sites (Jooble, Neuvoo, Google Jobs, LinkedIn Jobs) and do not use the listings to collect sign-ups or email addresses. |

## Rate limits — how often each source may be checked

| Source | Stated limit | Collection interval in the app |
| --- | --- | --- |
| Remote OK | `Crawl-delay: 1` (1s between requests); no API rate limit published; fetch a few times a day at most | 60 min |
| We Work Remotely | Not stated | 60 min |
| Himalayas | Keyed: 60/min, 10,000/day. Unkeyed: shared public allowance (a third-party test hit 429 after ~20 requests). Docs: "re-read the feed daily" | 60 min |
| Jobicy | 30 requests/second per IP (honour `Retry-After` on 429); sync no more than once per hour | 60 min |
| Remotive | **Max 4 times a day**; more than 2× per minute gets blocked | 360 min (6 hours) |
| F3 Jobs | Not stated (the site itself updates nightly) | 1440 min (once daily) — gentle |
| Working Nomads | Not stated | 60 min, once the endpoint is re-verified |

Set the interval on the Source row (`collection_interval`, minutes). The
scheduler picks changes up within 10 minutes without a restart. When a
source states no limit, the app stays conservative: at most once an hour,
at least 1 second between requests, one retry for transient errors only.

## Permission required — how to ask

For JobsNepal and InternSathi, automated collection needs written
permission first. A short email is enough — who you are, what the app is,
and what you will and will not do:

> Subject: Permission to list your job postings in a personal job aggregator
>
> Hello,
>
> I am a final-year BCA student building a small personal web app that
> collects IT job listings from Nepali job sites into one dashboard for
> my own job search. I would like to include listings from
> <JobsNepal / InternSathi> in it.
>
> The app would fetch your public listing pages, link every job back to
> your site for applications, credit you as the source, and respect your
> rate limits. It is for personal use only and the listings would not be
> passed on to any other site.
>
> May I have your written permission to do this? If yes, please let me
> know any conditions (frequency, attribution wording, pages to avoid).
>
> Thank you,
> Ayush Kharel — ayushkharel301@gmail.com

Do not collect from the source until the answer arrives in writing. When it
does, record the permission in the inventory and flip the Source row's
`permission_status` to Authorized in the same commit as the scraper.

## Prohibited sources — what is still allowed

Automated collection is off the table, permanently, for Merojob, Kumari
Job, LinkedIn Jobs, Indeed, Glassdoor, Wellfound, and Internshala. What a
human may still do is **manual entry**: browse the site yourself, note a
listing you care about, and add it through the Django admin or the app's
manual source type. That is a person reading a page, not a scraper — and it
is the only supported path for these sources.

## When a source blocks us

If a source starts blocking requests (HTTP 403/429, CAPTCHA, robots.txt
change), the run stops immediately, the ScraperLog records
`status=blocked`, and the Source row is disabled pending review. Blocked
requests are never retried aggressively. Re-check the source's robots.txt
and terms before re-enabling it, and update the inventory if the verdict
changed.

## Re-verifying a source

Re-check every source before building on it, and every few months after:

1. Fetch `/robots.txt`.
2. Re-open the terms page.
3. Re-open the API or RSS endpoint.
4. If anything changed, update `docs/source-inventory.md` **and** the Source
   row's `permission_status` in the same commit.

A source whose verdict drops from Authorized to anything else is disabled
the same day — the scheduler will not collect from it again.
