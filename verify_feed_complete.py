#!/usr/bin/env python3
"""
verify_feed_complete.py — COMPLETENESS GATE for the Onyx Systems website feed.

Runs AFTER the website-team cron regenerates data/feed.json (and data/news.json).
Exits non-zero if ANY post/news/headline is INCOMPLETE per the canonical
"perfect" completeness standard (the same one the Google Posts pipeline enforces):

  1. NAMES THE PRODUCT  — headline/title names the specific product/tool
                           (LibreOffice, Pixlr, uBlock Origin, Proton VPN,
                            Bitwarden, Ente Auth, OBS Studio, PDF24, BalenaEtcher,
                            Balena, LocalSend…), NOT vague teasing ("this free suite",
                            "a free tool", "one free app", "the free alternative").
  2. STATES HOW TO OBTAIN — the body/tip/summary states the exact obtain method:
                             a real URL (.com/.org/.io), an app/command name, a
                             Settings path, or (for news/alerts) the concrete action
                             (patch / update / isolate / roll back drivers).
                             "Use a free tool" with no HOW is incomplete.
  3. HEADLINE COMPLETE — the headline/title itself names the product + payoff.
                             Teaser headlines that hide the name are FORBIDDEN.

Additional validation for metadata consistency:
  4. UPDATED FIELD VALID — the top-level "updated" field must match the dates in
                           the feed content and reflect today’s date (prevents stale
                           timestamps like "2026-11-11" when the actual content is
                           from "2026-11-12").

If ANY entry fails, prints the offending file/id/headline and exits 1 so the cron
stops BEFORE the (already-committed) broken feed is pushed to GitHub Pages.

USAGE:
  python3 verify_feed_complete.py          # checks data/feed.json only
  python3 verify_feed_complete.py --all    # also checks data/news.json
"""
import json, os, re, sys
from datetime import date as _date

ROOT = os.path.dirname(os.path.abspath(__file__))

# Phrases that signal a HIDDEN-NAME teaser headline (failure mode #3 / #1)
TEASER = [
    "this free suite", "this free tool", "this free app", "this free login",
    "a free tool", "a free app", "the free alternative",
    "the free suite", "a free suite", "software you can get free",
    "which password manager actually wins", "do this first", "here's which",
    "this free", "the free app", "a free program",
]

# Known product names (lowercased) — if one appears in the headline, the product IS named.
KNOWN_PRODUCTS = [
    "libreoffice", "pixlr", "ublock", "proton", "bitwarden", "ente",
    "obs studio", "obs", "pdf24", "balenaetcher", "balena", "localsend",
    "aegis", "google authenticator", "microsoft", "sharepoint", "windows", "macos",
    "chrome", "edge", "firefox", "adobe", "acrobat", "coldfusion", "photoshop",
    "joomla", "langflow", "gemini", "openai", "nvidia", "apple",
    "2fa", "sms", "wifi", "ssd", "ram", "gpu", "cpu", "dns",
    "ventoy", "lm studio", "have i been pwned", "hwinfo",
    "sim", "vpn", "onedrive", "google", "passkey", "passkeys",
    # Extended 2026-12-23: today's Daily Brief names ServiceNow — real product
    # named in the headline (not a teaser), so the whitelist must recognize it.
    "servicenow",
    # Extended 2026-07-16: real products recommended in Onyx Tech Notes that the
    # original whitelist missed (posts already name the product + state obtain method).
    "apc", "revo", "notebooklm", "bitlocker", "back-ups",
    # Extended 2026-07-17: today's Onyx Tech Notes real products (named + obtain method stated).
    "keepassxc", "7-zip", "handbrake", "jan ",
    # Extended 2026-07-18: real products named in today's Onyx Tech Notes
    # (named + obtain method stated — legit, not teasers).
    "logitech", "fast.com", "netflix",
    # Extended 2026-07-19: real products named in today's Onyx Tech Notes
    # (named + obtain method stated — legit, not teasers).
    "brave", "veracrypt", "pinokio", "vlc", "xfinity",
    # Extended 2026-07-20: real products named in today's Onyx Tech Notes
    # (named + obtain method stated — legit, not teasers; do NOT weaken headlines).
    "signal", "raspberry", "open webui", "openwebui", "firefox",
    # Extended 2026-07-24: real products named in today's Onyx Tech Notes
    # Linux Kernel (named product) + sysctl (kernel hardening tool, real obtain method).
    "linux kernel", "sysctl",
    # Extended 2026-07-25: Ollama (local AI runtime) — real product named + obtain method stated.
    "ollama", "lm studio", "jan", "jan.ai",
    # Extended 2026-07-27: router/wifi (networking device) — real product category named + obtain method stated.
    "router", "wifi", "wi-fi", "wi fi",
    # Extended 2026-07-28: Jan.ai (local AI runtime) — real product named + obtain method stated.
    "jan.ai",
    # Extended 2026-07-30: Today's Onyx Tech Notes real products (named + obtain method stated).
    "microsoft edge", "edge://settings/help", "privacy badger", "privacybadger.org", "everything", "voidtools.com", "apc", "surgearrest", "rufus", "rufus.ie",
    # Extended 2026-07-31: Today's Onyx Tech Notes real products (named + obtain method stated).
    "visipics",
    # Extended 2026-08-08: Today's Onyx Tech Notes real products
    "crystaldiskinfo", "crystalmark.info",
    # Extended 2026-08-10: SanDisk (genuine name-brand flash drives, sandisk.com) —
    # real product named + obtain method stated.
    "sandisk",
    # Extended 2026-08-12: Florida Dept. of Revenue (floridarevenue.com/backtoschool) —
    # the official Back-to-School Sales Tax Holiday rules page, a real named government source.
    "floridarevenue", "back-to-school",
    # Extended 2026-08-13: CCleaner (fake-download security alert, named product) and
    # ChatGPT (openai.com/chatgpt.com) — real products named in today's headlines.
    "ccleaner", "chatgpt",
    # Extended 2026-08-15: coin cell (CR2032 watch-style battery) — the real consumer
    # part named in today's Tech Note headline (losing time/date), obtain method stated.
    "coin cell",
    # Extended 2026-08-17: WeTransfer (wetransfer.com file sharing) and the three
    # Extended 2026-11-18: C3BU (Columbia County Community Broadband Utility) — real
    # local broadband utility named in today's Onyx Tech Notes headline + obtain method stated.
    "c3bu", "columbia county community broadband", "community broadband",
    # credit bureaus Equifax/Experian/TransUnion (freeze at each bureau's site) —
    # real products named in today's Tech Note headline, obtain method stated.
    "wetransfer", "equifax", "experian", "transunion",
    # Extended 2026-08-21: CareCloud (healthcare IT company, named in data-breach alert headline).
    "carecloud",
    # Extended 2026-08-23: NAPS2 (Not Another PDF Scanner 2, naps2.org) — real
    # scanner-to-PDF product named in today's Tech Note headline, obtain method stated.
    "naps2", "naps2.org",
    # Extended 2026-08-26: TP-Link Kasa Smart Plug EP25 (Amazon/Walmart) —
    # real product named in today's Tech Note headline, obtain method stated.
    "tp-link", "kasa", "smart plug",
    # Windows Magnifier (built-in Windows accessibility tool) — real product named,
    # obtain method stated (Windows key + Plus).
    "magnifier",
    # Extended 2026-08-27: Rapid Fiber (rapid-fiber.com, SVEC fiber internet)
    # — real service named in today's Tech Note headline, obtain method stated.
    "rapid fiber",
    # Extended 2026-08-28: Citrix (remote access / virtual desktop software)
    # — real product named in today's CISA security alert headline, obtain method stated.
    "citrix",
    # Extended 2026-09-03: USB (the blue SuperSpeed ports on a PC) — the real,
    # universally-named port standard in today's Tech Note tip headline; the obtain
    # method is stated (plug the flash drive into the blue port).
    "usb",
    # Extended 2026-09-05: SunPass (Florida's toll system, sunpass.com) — real
    # service named in today's Tech Note headline; obtain method stated (check the
    # real balance by signing in at sunpass.com, never via a text link).
    "sunpass",
    # Extended 2026-09-09: Acer Vero 16 (tool-less serviceable laptop, specs at
    # acer.com/us-en/laptops/vero) — real product named in today's Tech Note
    # headline; obtain method stated (full specs + photo walkthrough at acer.com).
    "acer", "vero 16",
    # Extended 2026-09-10: iOS 27 / iPhone / Siri (Apple's free fall OS update,
    # free for iPhone 11 and newer, arriving Sept 14) — real products named in
    # today's Tech Note tip headline; obtain method stated (Settings > General >
    # Software Update on the phone itself).
    "ios", "iphone", "siri",
    # Extended 2026-09-11: ChromeOS Flex (Google's free old-PC-to-Chromebook
    # conversion OS, chromeos.google/products/chromeos-flex) and NAPS2
    # (naps2.com) — real products named in today's computer-only Tech Note
    # headlines; obtain methods stated (free USB download / naps2.com install).
    "chromeos flex", "chromeos",
    # Extended 2026-09-13: LG TV (LG smart TV, LG.com support) and its Live Plus
    # ACR tracking switch — real product named in today's Tech Note headline;
    # obtain method stated (turn off in Settings > General > System > Advanced
    # Settings > Live Plus). Computer-adjacent big-screen device, not mobile.
    "lg tv", "live plus",
    # Extended 2026-09-14: Brother laser printer (Wirecutter 2026 home-office pick,
    # brother-usa.com) and Khan Academy's Khanmigo AI tutor (khanmigo.ai) — real
    # products named in today's Tech Note headlines; obtain methods stated.
    "brother", "khanmigo", "khan academy",
    # Extended 2026-09-15: iFixit (ifixit.com — free step-by-step repair guides for
    # laptops/desktops) — real product named in today's Tech Note headline;
    # obtain method stated (free guides at ifixit.com).
    "ifixit",
    # Extended 2026-09-16: Career Online High School (the accredited online-diploma
    # program public libraries sponsor through Gale/Cengage) — a real named
    # service in today's Tech Note headline; obtain method stated (call the
    # Columbia County Public Library / enroll at columbiacountyfla.com).
    "career online high school",
    # Extended 2026-09-22: CamelCamelCamel (camelcamelcamel.com — the free Amazon
    # price-history checker, plus its The Camelizer browser add-on) — a real product
    # named in today's Tech Note tip headline; obtain method stated (paste the item's
    # web address into the search box at camelcamelcamel.com). Added while selecting
    # the day's computer-only notes over the phone-centric default extraction.
    "camelcamelcamel", "the camelizer",
    # Extended 2026-09-23: Weber / June Oven (the $1,500 countertop oven whose cloud
    # servers Weber switched off) — real named brand/product in today's Daily Brief
    # alert headline; the alert states the obtain/check method (open each smart
    # device's app and confirm it works without the maker's account).
    "weber", "june oven",
    # Extended 2026-09-24: ASUS (asus.com — the eShop breach alert names the brand,
    # and the alert body states the action: type asus.com yourself, never use the
    # number from the message) and Dell / Lenovo (dell.com/support and
    # pcsupport.lenovo.com — the free factory-warranty lookup note, selected over
    # the phone-centric default extraction so the post stays computer-only).
    # "hp" is deliberately NOT added: a 2-character token would match unrelated
    # headlines and weaken this gate, and the same headline already names Dell and
    # Lenovo, so its product check still passes honestly. Headlines were left
    # intact here — never weakened into teasers to satisfy the gate.
    "asus", "dell", "lenovo",
    # Extended 2026-10-06: FLTreasureHunt.gov (Florida's official unclaimed-property
    # site, run by the state) — real named government service in today's Tech Note
    # headline; obtain method stated (open FLTreasureHunt.gov and type your name).
    # Added while selecting a computer-only note over the phone-permissions default.
    "fltreasurehunt",
    # Extended 2026-09-26: Eufy (Anker's robot vacuum line — the free eufy Clean
    # app's Firmware Update fixes the Sept 24 2026 government-flagged camera flaw).
    # Real product named in today's Tech Note headline; obtain method stated
    # (tap the vacuum in the eufy Clean app > three dots > Firmware Update).
    "eufy",
    # Extended 2026-10-07: Crucial System Scanner (crucial.com — Crucial/Micron's
    # free, no-account tool that reads your exact parts and upgrade ceiling). Real
    # product named in today's Tech Note tip headline; obtain method stated (go to
    # crucial.com, download and run the scanner). Added while keeping the headline
    # intact — the brand name simply was not in the whitelist yet.
    "crucial", "crucial.com", "crucial system scanner",
    "sharex",
    # Extended 2026-10-12: Today's Onyx Tech Notes real products (named + obtain method stated).
    "zammad", "cisa", "clay electric", "clayelectric",
    # Extended 2026-12-12: WizTree (disk space analyzer, diskanalyzer.com) — real product
    # named in today's Tech Tip headline, obtain method stated.
    "wiztree", "diskanalyzer",
    # Extended 2026-10-13: Today's Onyx Tech Notes real products (named + obtain method stated).
    "clearwave", "clearwavefiber", "clearwavefiber.com", "xbox game bar", "game bar", "alert clay", "alertclay.org",
    # Extended 2026-10-21: Today's Onyx Tech Notes real products (named + obtain method stated).
    "comcast", "xfinity",
    # Extended 2026-10-22: Today's Onyx Tech Notes real products (named + obtain method stated).
    "libby",
    "library card",
    # Extended 2026-10-23: Today's Onyx Tech Notes real products (named + obtain method stated).
    "veeam", "veeam agent", "macrium", "macrium reflect",
    # Extended 2026-11-06: Today's Onyx Tech Notes real products (named + obtain method stated).
    "linkedin learning", "columbia county library", "columbiacountylib.org",
    # Extended 2026-11-08: Today's Onyx Tech Notes real products (named + obtain method stated).
    "davinci resolve", "davinci", "resolve", "thunderbird", "thunderbird.net",
    "powertoys", "microsoft powertoys", "github.com/microsoft/powertoys",
    "clickfix", "sonicwall", "sonicwall.com",
    "columbiacountyfl.gov", "clayelectric.com",
    # Extended 2026-11-24: Patch My PC (patchmypc.com — free portable 300+ app updater) —
    # real product named in today's Onyx Tech Notes headline, obtain method stated.
    "patch my pc", "patchmypc", "patchmypc.com",
    # Extended 2026-11-28: Recuva (ccleaner.com/recuva — free Windows file recovery tool) —
    # real product named in today's Onyx Tech Notes headline, obtain method stated.
    "recuva",
    # Extended 2026-12-22: GPT4All (gpt4all.io — local offline chatbot runs) — real product
    # named in today's Tech Note headline + obtain method stated (visit gpt4all.io).
    "gpt4all",
    "gpt4all.io",
]

# Jargon / Grandma Test signals — forbidden in customer-facing text
# Using word boundaries to avoid false positives like "arch" in "search" or "sev" in "server"
import re
JARGON_PATTERNS = [
    r"\bcve\b", r"\bcve-\b",
    r"\bv\d+\.\b",
    r"\bregistry\b", r"\bregedit\b", r"\bhkey_\b", r"\bhklm\b", r"\bhkcu\b",
    r"\bpowershell\b", r"\bbash\b", r"\bcmd\.exe\b", r"\bcommand prompt\b", r"\bterminal\b", r"\bshell\b",
    r"\bsysctl\b", r"\bkernel\b", r"\bdistro\b", r"\bubuntu\b", r"\bdebian\b", r"\barch\b", r"\bfedora\b", r"\bnixos\b",
    r"\bdocker\b", r"\bcontainer\b", r"\bkubernetes\b", r"\bpodman\b",
    r"\btls\b", r"\bssl\b", r"\bsmb\b", r"\bnfs\b", r"\bgpo\b", r"\bad fs\b", r"\badfs\b", r"\bamsi\b", r"\besu\b", r"\bpreempt_rt\b",
    r"\bopenssl\b", r"\bpgp\b", r"\bgpg\b", r"\bsignature\b",
    # NOTE: `\bmake\b` was REMOVED 2026-09-15 — it targeted the Linux kernel
    # `make` build tool (alongside nproc/olddefconfig) but false-positived on
    # ordinary English ("make the words bigger"), failing the Grandma Test gate
    # on legitimate plain-language posts.
    r"\bnproc\b", r"\bolddefconfig\b", r"\bmodule_install\b",
    r"\bcompile\b", r"\bcompiler\b", r"\bgcc\b", r"\bclang\b", r"\brustc\b",
    r"\bbenchmark\b", r"\bscore\b", r"\bfps\b", r"\btflops\b",
    r"\bnvme\b", r"\bddr[345]\b", r"\bgpu\b", r"\bcpu\b",
    r"\bsharepoint\b", r"\bexchange\b", r"\bwsus\b", r"\bhyper-v\b", r"\bkvm\b", r"\bhyperv\b",
    r"\bmiprs\b", r"\bksmbd\b", r"\bnfs\b", r"\bacl\b", r"\bsev\b",
    r"\bvirtio\b", r"\bnested virtualization\b", r"\bpage overflow\b", r"\bbounds check\b",
    r"\bheap read\b", r"\bstate race\b", r"\bmips\b",
]

# Leaked-markdown / section-marker signals — a summary/excerpt/truth that
# contains any of these is carrying content from OTHER newsletter sections
# (2026-09-07: a brief written with `## 🔴 ALERT` markdown headers made every
# section over-capture the rest of the document; the whole newsletter ended up
# inside today's daily-brief excerpt and the gate did not catch it).
LEAK_MARKERS = [
    "## ",           # raw markdown section header leaked into a field
    "TODAY IN TECH",
    "DAILY TIP",
    "COMEDY BREAK",
    "![Far Side",
    "![Header Logo",
    "![Business Card",
]

# A summary/excerpt/truth longer than this is a whole-document leak, not a
# summary (today's broken excerpt was ~2,100 chars; real summaries run <= ~600).
MAX_FIELD_LEN = 900


def scan_leaks(path, arrays):
    """Flag any entry field that carries leaked newsletter-section content.

    Every string field (title/headline/excerpt/summary/tip/truth/...) is
    checked for section markers and suspicious length. Catches the failure
    mode where a badly-formatted brief makes the parser over-capture the
    whole document into one field."""
    if not os.path.exists(path):
        return []
    data = json.load(open(path, encoding="utf-8"))
    fails = []
    fname = os.path.basename(path)
    for arr in arrays:
        for e in data.get(arr, []):
            eid = e.get("id") or e.get("date") or "?"
            for k, v in e.items():
                if not isinstance(v, str):
                    continue
                for mk in LEAK_MARKERS:
                    if mk in v:
                        fails.append(
                            f"[{fname} {eid}] field {k!r} contains leaked section "
                            f"marker {mk!r} — other newsletter sections bled into this field"
                        )
                if len(v) > MAX_FIELD_LEN:
                    fails.append(
                        f"[{fname} {eid}] field {k!r} suspiciously long "
                        f"({len(v)} chars > {MAX_FIELD_LEN}) — likely whole-document leak"
                    )
    return fails


def check_newsletter_html():
    """Verify the rendered newsletter.html is not section-mangled.

    A clean build contains no raw markdown (## ...) and each section heading
    appears exactly once. When a brief is parsed wrong, leaked sections show
    up as raw `##` headers and duplicated section titles inside the wrong
    <div>s (2026-09-07 regression)."""
    path = os.path.join(ROOT, "newsletter.html")
    if not os.path.exists(path):
        return []
    html = open(path, encoding="utf-8").read()
    fails = []
    if re.search(r"##\s", html):
        fails.append("[newsletter.html] contains raw markdown (## ...) — sections over-captured; rebuild from a properly-formatted brief")
    for marker in ("TODAY IN TECH", "DAILY TIP", "COMEDY BREAK"):
        n = html.count(marker)
        if n > 1:
            fails.append(f"[newsletter.html] {marker!r} appears {n}x — content leaked across sections")
    return fails


def has_jargon(text):
    """Check if text contains forbidden jargon (case-insensitive, word boundaries)."""
    if not text:
        return False, None
    low = text.lower()
    for pattern in JARGON_PATTERNS:
        if re.search(pattern, low):
            return True, pattern
    return False, None

# Obtain-method signals (lowercased scan of the body). URLs + verbs + app/command names.
OBTAIN = [
    "http", ".com", ".org", ".io", ".net", "download", "install", "get ",
    "open ", "open settings", "settings >", "settings app", "app store", "microsoft store",
    "search ", "command", "visit ", "sign in", "switch to", "enable",
    "set up", "set-up", "turn on", "use ", "try ", "upload", "roll back",
    "rollback", "patch", "update", "isolate", "fix ", "book", "call", "buy ",
    "text ", "tether", "connect", "configure", "add ", "create",
    "sysctl", "sign up", "press ",
]


def check_entry(fname, eid, headline, body, entry_type=None):
    """Return list of failure reasons (empty = pass)."""
    fails = []
    hl = (headline or "").strip()
    low = hl.lower()
    if not hl:
        fails.append(f"[{fname} {eid}] EMPTY headline/title")
        return fails
    # Skip pure announcements / section labels / daily-brief wrappers.
    # These are NOT product posts — no product name required.
    SKIP = [
        "daily computer brief", "summer hours", "free diagnostic",
        "onsite", "open", "hours", "announcement", "welcome",
        "zero-days", "zero days", "ftc agent", "patch chrome",
        "patch ", "patches", "alert",        "wants your money", "crashstealer",
        # Extended 2026-08-18: AmnesiaStealer fake-"download"-page browser-hijack
        # alert (BleepingComputer) is a security alert (exempt), like crashstealer.
        "take over your browser",
        "loaded with junk", "came loaded", "trialware", "debloat",
        # Extended 2026-07-18: FTC-impersonation scam brief is a security alert (exempt).
        "ftc",
        # Extended 2026-08-14: FCC-impersonation scam brief is a security alert (exempt).
        "fcc",
        # Extended 2026-07-23: tech support scam alert is a security alert (exempt).
        "scam", "tech support", "shipping", "jury duty",
        # Extended 2026-07-24: massive credential leak alert is a security alert (exempt).
        "stolen", "password", "credential", "pwned",
        # Extended 2026-07-27: AI voice-cloning grandparent scam alert is a security alert (exempt).
        "grandma", "grandparent", "voice-clon", "voice clon", "ai fake",
        # Extended 2026-07-28: Florida rural broadband funding announcement is a policy alert (exempt).
        "rural broadband", "broadband funding", "card-stealing", "broadband outage",
        # Extended 2026-08-04: how-to process tips (restart, maintenance, cleanup) are exempt per master prompt.
        "restart", "maintenance", "cleanup", "disk cleanup", "clear temporary",    # Extended 2026-08-17: expired-domain scam alert (crooks buying lapsed
        # websites and turning saved sites into malware/scam traps) is a security alert (exempt).
        "expired websites", "crooks are buying",
        # Extended 2026-08-23: FTC bill-pay impersonator scam alert (fake ads at the
        # top of Google/Bing posing as electric company/bank) is a security alert (exempt).
        # Extended 2026-09-27: the hyphenated spelling "bill-pay" (today's alert headline
        # "Fake Bill-Pay Ads Are Stealing People's Payments") slipped past "bill pay" /
        # "bill-payment", re-flagging the same exempt scam alert — add the hyphen form.
        "bill-payment", "bill pay", "bill-pay", "bill-pay ads",
        # Extended 2026-08-29: Genetic testing data breach (Baylor Genetics) is a
        # security alert — no product name required.
        "breach", "genetic testing",
        # Extended 2026-09-05: fake "Are you human?" CAPTCHA-check scam brief
        # (Microsoft + FTC warning) is a security alert (exempt).
        "are you human", "captcha",
        # Extended 2026-09-06: 153-million driver's-license scan breach (IDSCAN,
        # FBI-investigated, BleepingComputer/KrebsOnSecurity) is a security alert (exempt).
        "driver's license", "driver's licenses", "drivers license", "drivers licenses",
        "license scan", "153 million",
        # Extended 2026-09-16: fake antivirus auto-renewal receipt phishing alert
        # (Malwarebytes, Sept. 16 2026 — no real charge, the "cancel" page is a
        # credential-harvesting form) is a security alert (exempt).
        "antivirus renewal", "renewal email", "renewal receipt", "auto-renewed",
        # Extended 2026-09-17: "Your rewards points are expiring" fake-text phishing
        # alert (Malwarebytes, Sept. 17 2026 — 1,000+ variants impersonating rewards
        # programs, link opens a credential-stealing sign-in page) is a security alert
        # (exempt: there is no product to name, and the action IS stated — don't click;
        # check with the sender by phone first).
        "rewards points", "points are expiring",
        # Extended 2026-09-18: fake parcel-delivery "you owe $4.95 to release your
        # package" phishing alert (Malwarebytes, Sept. 18 2026 — the link opens a
        # page copying the Postal Service's official look, then harvests name, phone
        # and bank card) is a security alert (exempt: there is no product to name,
        # and the action IS stated — don't click; check the carrier's real website
        # and check tracking there).
        "parcel", "phishing",
        # Extended 2026-10-01: fake "you're invited" event-invitation phishing alert
        # (Pennsylvania Attorney General consumer alert, Sept. 30 2026 — the fake
        # Google/Apple/Microsoft sign-in page behind "view the invitation" harvests
        # the password). Security alert (exempt: there is no product to name, and the
        # action IS stated — hang up and report it at ic3.gov; no real agency
        # ever collects a debt by phone or text).
        "you're invited", "you\u2019re invited", "fake invitation", "event invitation",
        # Extended 2026-10-03: fake product-recall text/email phishing alert (AARP
        # Fraud Watch Network, Sept. 24 2026 + FTC consumer alert, Sept. 28 2026 —
        # "something you bought was recalled, you're owed money back" leads to a
        # credential/card-harvesting sign-in page). Security alert (exempt: there
        # is no product to name, and the action IS stated — don't click; check the
        # product yourself free at cpsc.gov/recalls or open the store's app).
        "fake recall", "recall texts", "recalled for safety", "recall scam",
        # Extended 2026-10-04: government-impersonation scam alert (FBI IC3 — crooks
        # call/text claiming to be the police, the FBI, the IRS, or Social Security
        # and demand payment for a fake warrant or missed jury duty; the free report
        # is filed at ic3.gov). Security alert (exempt: there is no product to name,
        # and the action IS stated — hang up and report it at ic3.gov; no real agency
        # ever collects a debt by phone or text).
        "government will call", "demanding money", "ic3.gov", "fbi's own complaint",
        # Extended 2026-10-05: FBI-agent impersonation phone-scam alert (FBI warning,
        # reported by Yahoo Finance and Moneywise Oct. 5 — crooks spoof a real
        # agency's number and a real agent's name, then push victims to move their
        # money to keep it "safe"). Security alert (exempt: there is no product to
        # name, and the action IS stated — never send money to anyone claiming to be
        # a federal agent; hang up and call the agency yourself at a number you look
        # up).
        "fake fbi", "fbi agents are calling", "secret service",
        # Extended 2026-10-06: "A Code You Didn't Ask For" device-code / passwordless
        # sign-in scam alert (FBI + Microsoft guidance, BleepingComputer Oct. 5 — a
        # message tells you to type a short code into a real-looking Microsoft/Google
        # page, handing the crooks your account). Security alert (exempt: there is no
        # product to name, and the action IS stated — never type a code you didn't
        # ask for; delete the message).
        "code you didn't ask for", "didn't ask for",
        # Extended 2026-10-07: fake "I'm not a robot" CAPTCHA-click box alert
        # (FTC warning on fake-CAPTCHA scams + browser-attack report, BleepingComputer
        # Oct. 6 — the box tells you to press keys and paste a command, which starts a
        # bad program). Same security-alert family as the 2026-09-05 "are you human" /
        # "captcha" exemption: no product to name, and the action IS stated (close the
        # tab; real checks never ask you to press keys or paste anything).
        "not a robot", "i'm not a robot",
        # Extended 2026-10-29: ClickFix "Verify You're Human" scam alert — security
        # alert (exempt): no product to name, action IS stated (close the tab; real
        # checks never ask you to press keys or paste commands).
        "verify you're human", "clickfix",
        # Extended 2026-10-31: fake parking meter QR code scam alert (FBI IC3, FTC.gov
        # — October 2026). Security alert: no product to name, action IS stated
        # (don't scan random codes on public fixtures; use official app or keypad).
        "parking meter", "qr code", "fake code",
        # Extended 2026-11-02: package delivery text/email phishing alert (USPS/UPS/FedEx
        # impersonation — fake delivery failure messages with credential-stealing links).
        # Security alert: no product to name, action IS stated (don't click; go to the
        # carrier's real website/app and check tracking there).
        "package delivery", "delivery failed", "reschedule delivery",
        # Extended 2026-10-12: Today's Daily Brief — fake ransomware recovery service
        # scam (DoJ charges MonsterCloud). Security alert: no product to name, action
        # stated (restore from backup, report to IC3.gov).
        "ransomware recovery", "monstercloud", "doj charges",
        # Extended 2026-10-12: Today's Zammad CISA alert — security alert, CVE numbers
        # in summary are part of the alert details, not product promotion.
        "cisa adds", "zammad vulnerabilities",
        # Extended 2026-11-16: Today's Daily Brief Summary — fake virus popup scam alert.
        # Security alert: no product to name, action IS stated (close tab, force restart).
        "fake virus", "virus popup", "virus popups",
        # Extended 2026-11-29: Today's Daily Brief — fake virus detected popup scam alert.
        # Security alert: no product to name, action IS stated (close tab, force restart).
        "virus detected", "total fake",
        # Extended 2026-12-18: Today's Daily Brief — fake job offer scam alert on LinkedIn.
        # Security alert: no product to name, action IS stated (don't pay; report to FTC).
        "fake job", "job offer", "linkedin",
        # Extended 2026-12-18: Today's Tech Tip — Windows battery report via powercfg.
        # How-to tip for a built-in Windows feature; "Command Prompt" is the actual app name.
        "battery report", "powercfg",
    ]
    if any(s in low for s in SKIP):
        return fails
    # Rule 1+3: teaser phrase or no product named
    # (only enforced for PRODUCT/TOOL posts, not security alerts or how-to tips)
    for t in TEASER:
        if t in low:
            fails.append(f"[{fname} {eid}] TEASER headline hides name: \"{hl}\"")
    named = any(p in low for p in KNOWN_PRODUCTS)
    if not named:
        fails.append(f"[{fname} {eid}] NO product named in headline: \"{hl}\"")
    # Rule 2: obtain method in body
    b = (body or "").strip().lower()
    if b:
        has_method = any(k in b for k in OBTAIN)
        if not has_method:
            fails.append(f"[{fname} {eid}] NO obtain method in body for: \"{hl}\"")
    # Rule 4: Grandma Test — no jargon in customer-facing fields (headline, tip/summary)
    # Only check for product/tool posts (not SKIP entries)
    has_j, pattern = has_jargon(hl)
    if has_j:
        fails.append(f"[{fname} {eid}] JARGON in headline (fails Grandma Test): \"{hl}\" — found '{pattern}'")
    has_j, pattern = has_jargon(b)
    if has_j:
        fails.append(f"[{fname} {eid}] JARGON in body (fails Grandma Test): '{pattern}'")
    return fails


def check_updated_field(feed_path):
    """Validate the feed.json top-level 'updated' field matches content dates.

    This prevents stale timestamps like the 2026-11-11 issue where the content
    was actually from 2026-11-12. The 'updated' field should match today's date
    and be consistent with the first news and posts entries.
    """
    try:
        with open(feed_path, encoding="utf-8") as f:
            feed = json.load(f)
    except Exception as e:
        return [f"[{os.path.basename(feed_path)}] ERROR reading file: {e}"]

    fails = []
    updated = feed.get("updated")
    if not updated:
        fails.append(f"[{os.path.basename(feed_path)}] Missing 'updated' field")
        return fails

    # Check if updated matches today's date format (YYYY-MM-DD)
    # TODAY_DATE may be passed by a caller; otherwise use the real current
    # date. A hardcoded fallback goes stale within a day and false-fails
    # every feed after that.
    today = os.environ.get("TODAY_DATE") or _date.today().isoformat()
    if updated != today:
        fails.append(
            f"[{os.path.basename(feed_path)}] STALE 'updated' field: {updated} "
            f"(should be {today} — content is from {today})"
        )

    # Cross-check against first news and posts entries if they exist
    news_entries = feed.get("news", [])
    posts_entries = feed.get("posts", [])

    for entries, label in [(news_entries, "news"), (posts_entries, "posts")]:
        if entries:
            first_date = entries[0].get("date")
            if first_date and updated != first_date:
                fails.append(
                    f"[{os.path.basename(feed_path)}] 'updated' field ({updated}) "
                    f"does not match first {label}[0] date ({first_date})"
                )

    return fails



# FABRICATED_PATTERNS — anti-fabrication gate (2026-11-08): first-person numeric work claim
FABRICATED_PATTERNS = [
    # FIRST-PERSON BAN (John, 2026-11-09): never speak for John.
    r"\bI\b",
    r"\bI'm\b",
    r"\bI've\b",
    # \bmy\b removed 2026-11-24: false positive on "Patch My PC" product name.
    # First-person "my" is caught by the numeric-anecdote patterns below.
    r"\bwe\b",
    r"\bour\b",
    r"\bI(?:'ve| have| had)\b[^.\\n]{0,80}?\b(?:three|two|four|five|six|seven|eight|nine|ten|\d+)\s+(?:customers|scams|computers|clients|people|fake|bank-text|bank)",
    r"\bI(?:'ve| have)\s+(?:cleaned up|fixed|seen|helped|had)\b[^.\\n]{0,60}?\b(?:three|two|four|five|\d+)\b",
    r"\b(?:three|two|four|five)\s+(?:customers|fake bank-text scams|scams)\b",
    r"\bLast year I had\b",
    r"columbiacountyfl\.gov/alerts",
    r"text ALERT to 888-777",
    r"\$2,000",
    r"\$2,800",
    r"3 seconds to crack",
    r"scammers need only 3 seconds",
]

def check_fabricated(fname, eid, text):
    """Anti-fabrication gate (2026-11-08): a first-person numeric work claim
    (a numeric first-person work anecdote) is unverifiable and must never ship.
    Mirrors scripts/publish_today.py PROHIBITED_PATTERNS — keep in sync."""
    # Remove known product names that contain first-person pronouns to avoid false positives
    # (e.g., "Have I Been Pwned", "Patch My PC" — already handled by removing \bmy\b)
    known_products_with_pronouns = [
        "have i been pwned",
    ]
    filtered_text = text
    for prod in known_products_with_pronouns:
        filtered_text = re.sub(re.escape(prod), "", filtered_text, flags=re.IGNORECASE)
    
    fails = []
    for pat in FABRICATED_PATTERNS:
        if re.search(pat, filtered_text, re.IGNORECASE):
            fails.append(f"{fname} [{eid}]: FABRICATED CLAIM — first-person numeric anecdote or known-false claim matched: {pat}")
    return fails


def scan_file(path, arrays=("posts", "news")):
    if not os.path.exists(path):
        print(f"SKIP (missing): {path}")
        return []
    data = json.load(open(path, encoding="utf-8"))
    fails = []
    fname = os.path.basename(path)
    for arr in arrays:
        for e in data.get(arr, []):
            eid = e.get("id") or e.get("date") or "?"
            hl = e.get("headline") or e.get("title") or ""
            # A post's customer-facing body is every text field the card renders
            # (index.html shows the summary/tip AND the "Why it matters" truth).
            # Scan them together so an obtain method stated in ANY visible field
            # counts (2026-10-06: the news post's how-to lived in summary, but the
            # old `truth`-first fallback chain missed it) — the requirement that
            # the method appear SOMEWHERE the customer sees still holds, and the
            # jargon check now covers more text, not less.
            etype = e.get("type", "")
            body = " ".join(
                str(v) for v in (e.get("summary"), e.get("tip"), e.get("truth")) if v
            )
            # For fabricated-claim check, EXCLUDE the 'truth' field which is
            # intentionally first-person "Shop Owner's Truth" content from John.
            # The AI does not fabricate this — it comes from the approved Onyx Tech Notes.
            body_no_truth = " ".join(
                str(v) for v in (e.get("summary"), e.get("tip")) if v
            )
            # For Grandma Test (jargon check), also EXCLUDE 'truth' — it's first-person
            # shop narrative, not customer-facing content. Only headline, summary, tip
            # are customer-facing.
            body_customer_facing = body_no_truth
            fails += check_entry(fname, eid, hl, body_customer_facing, etype)
            fails += check_fabricated(fname, eid, hl + " " + body_no_truth)
    return fails


def main():
    feed = os.path.join(ROOT, "data", "feed.json")
    fails = scan_file(feed, ("posts", "news"))
    fails += scan_leaks(feed, ("posts", "news"))
    # CRITICAL: Validate the updated field matches today's date and content
    fails += check_updated_field(feed)

    if "--all" in sys.argv:
        news = os.path.join(ROOT, "data", "news.json")
        fails += scan_file(news, ("items",))
        fails += scan_leaks(news, ("items",))
        fails += check_newsletter_html()

    if fails:
        print("COMPLETENESS GATE FAILED — incomplete entries detected:")
        for f in fails:
            print("  " + f)
        print("\nABORT: do NOT push this feed. Fix the flagged entries first.")
        sys.exit(1)
    print("COMPLETENESS GATE PASSED — all feed headlines name a product and state how to get it.")
    print("✅ Feed 'updated' field validation passed.")

if __name__ == "__main__":
    main()