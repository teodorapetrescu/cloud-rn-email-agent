import base64
import json
import os
import re
from datetime import datetime, timedelta

import requests
from pydantic import BaseModel
import anthropic
from uipath.platform import UiPath


# ─── Confluence config ────────────────────────────────────────────────────────
CONFLUENCE_BASE_URL = os.environ.get("CONFLUENCE_BASE_URL", "https://your-org.atlassian.net/wiki")
CONFLUENCE_PARENT_PAGE_ID = os.environ.get("CONFLUENCE_PARENT_PAGE_ID", "")  # Parent page for RN email drafts

# ─── GitHub config ────────────────────────────────────────────────────────────
GITHUB_REPO = os.environ.get("GITHUB_REPO", "your-org/your-docs-content-repo")
GITHUB_API_BASE = f"https://api.github.com/repos/{GITHUB_REPO}/contents"

# Year-anchor prefixes whose monthly siblings use plain {month}-{year} naming (prefix is dropped).
_IGNORED_YEAR_ANCHOR_PREFIXES = [
    "release-notes-",
    "aic-cloud-",
    "test-manager-cloud-release-notes-",
]


# ─── Product list ─────────────────────────────────────────────────────────────
# github_folder:     folder in UiPath/uipath-docs-content — no year, year is derived at runtime.
# year_anchor_tmpl:  pattern for the fallback year file; default "{year}" → "2026.md", "2027.md"…
#                    Prefixed: "cm-{year}" → cm-2026.md; "release-notes-{year}" → release-notes-2026.md.
# docs_url_base:     base docs.uipath.com URL (no year), used only for email link generation.
# extra_github:      additional chapters fetched and combined under this product entry.
PRODUCTS = [
    {
        "name": "Action Center",
        "github_folder": "action-center/automation-cloud/latest/release-notes",
        "docs_url_base": "https://docs.uipath.com/action-center/automation-cloud/latest/release-notes",
        "rn_text": "Action Center release notes",
    },
    {
        "name": "Agents",
        "github_folder": "agents/automation-cloud/latest/release-notes",
        "docs_url_base": "https://docs.uipath.com/agents/automation-cloud/latest/release-notes",
        "rn_text": "Agents release notes",
    },
    {
        "name": "AI Center",
        "github_folder": "ai-center/automation-cloud/latest/release-notes",
        "docs_url_base": "https://docs.uipath.com/ai-center/automation-cloud/latest/release-notes",
        "rn_text": "AI Center release notes",
    },
    {
        "name": "AI Computer Vision",
        "github_folder": "ai-computer-vision/automation-cloud/latest/release-notes",
        "docs_url_base": "https://docs.uipath.com/ai-computer-vision/automation-cloud/latest/release-notes",
        "rn_text": "AI Computer Vision release notes",
    },
    {
        "name": "Apps",
        "github_folder": "apps/automation-cloud/latest/release-notes",
        "docs_url_base": "https://docs.uipath.com/apps/automation-cloud/latest/release-notes",
        "rn_text": "Apps release notes",
    },
    {
        "name": "Automation Cloud Administration",
        "github_folder": "automation-cloud/automation-cloud/latest/release-notes",
        "docs_url_base": "https://docs.uipath.com/automation-cloud/automation-cloud/latest/release-notes",
        "rn_text": "Automation Cloud release notes",
    },
    {
        # ACR release notes live inside the Orchestrator release notes.
        "name": "Automation Cloud Robots (within Orchestrator RN)",
        "github_folder": "orchestrator/automation-cloud/latest/release-notes",
        "docs_url_base": "https://docs.uipath.com/orchestrator/automation-cloud/latest/release-notes",
        "url_label": "Orchestrator release notes",
        "rn_text": "Orchestrator release notes",
    },
    {
        "name": "Automation Hub",
        "github_folder": "automation-hub/automation-cloud/latest/release-notes",
        "docs_url_base": "https://docs.uipath.com/automation-hub/automation-cloud/latest/release-notes",
        "rn_text": "Automation Hub release notes",
    },
    {
        "name": "Automation Ops",
        "github_folder": "automation-ops/automation-cloud/latest/release-notes",
        "docs_url_base": "https://docs.uipath.com/automation-ops/automation-cloud/latest/release-notes",
        "rn_text": "Automation Ops release notes",
    },
    {
        "name": "Data Fabric",
        "github_folder": "data-service/automation-cloud/latest/release-notes",
        "docs_url_base": "https://docs.uipath.com/data-service/automation-cloud/latest/release-notes",
        "rn_text": "Data Fabric release notes",
    },
    {
        "name": "Document Understanding",
        "github_folder": "document-understanding/automation-cloud/latest/release-notes",
        "docs_url_base": "https://docs.uipath.com/document-understanding/automation-cloud/latest/release-notes",
        "rn_text": "Document Understanding release notes",
    },
    {
        "name": "Healing Agent",
        "github_folder": "agents/automation-cloud/latest/release-notes-ha",
        "docs_url_base": "https://docs.uipath.com/agents/automation-cloud/latest/release-notes-ha",
        "rn_text": "Healing Agent release notes",
    },
    {
        "name": "Industry & Department Solutions",
        "github_folder": "industry-department-solutions/automation-cloud/latest/financial-services-release-notes",
        "docs_url_base": "https://docs.uipath.com/industry-department-solutions/automation-cloud/latest/financial-services-release-notes",
        "url_label": "Financial Services Solutions",
        "rn_text": "Industry & Department Solutions release notes",
        "extra_github": [
            {
                "github_folder": "industry-department-solutions/automation-cloud/latest/supply-chain-retail-release-notes",
                "year_anchor_tmpl": "{year}-inventory-management",
                "docs_url_base": "https://docs.uipath.com/industry-department-solutions/automation-cloud/latest/supply-chain-retail-release-notes",
                "label": "Supply Chain & Retail Solutions (Inventory Management)",
            },
            {
                "github_folder": "industry-department-solutions/automation-cloud/latest/supply-chain-retail-release-notes",
                "year_anchor_tmpl": "{year}-commercial-pricing",
                "docs_url_base": "https://docs.uipath.com/industry-department-solutions/automation-cloud/latest/supply-chain-retail-release-notes",
                "label": "Supply Chain & Retail Solutions (Commercial Pricing)",
            },
            {
                "github_folder": "industry-department-solutions/automation-cloud/latest/supply-chain-retail-release-notes",
                "year_anchor_tmpl": "{year}-merchandising",
                "docs_url_base": "https://docs.uipath.com/industry-department-solutions/automation-cloud/latest/supply-chain-retail-release-notes",
                "label": "Supply Chain & Retail Solutions (Merchandising)",
            },
            {
                "github_folder": "industry-department-solutions/automation-cloud/latest/healthcare-release-notes",
                "docs_url_base": "https://docs.uipath.com/industry-department-solutions/automation-cloud/latest/healthcare-release-notes",
                "label": "Healthcare Solutions",
            },
        ],
    },
    {
        "name": "Insights",
        "github_folder": "insights/automation-cloud/latest/release-notes",
        "docs_url_base": "https://docs.uipath.com/insights/automation-cloud/latest/release-notes",
        "rn_text": "Insights release notes",
    },
    {
        "name": "Integration Service",
        "github_folder": "integration-service/automation-cloud/latest/release-notes",
        "docs_url_base": "https://docs.uipath.com/integration-service/automation-cloud/latest/release-notes",
        "rn_text": "Integration Service release notes",
    },
    {
        "name": "IXP",
        "github_folder": "ixp/automation-cloud/latest/release-notes",
        "docs_url_base": "https://docs.uipath.com/ixp/automation-cloud/latest/release-notes",
        "rn_text": "IXP release notes",
        "extra_github": [
            {
                "github_folder": "ixp/automation-cloud/latest/release-notes",
                "year_anchor_tmpl": "cm-{year}",
                "docs_url_base": "https://docs.uipath.com/ixp/automation-cloud/latest/release-notes",
                "label": "Communications Mining",
            },
            {
                "github_folder": "ixp/automation-cloud/latest/release-notes",
                "year_anchor_tmpl": "ucd-{year}",
                "docs_url_base": "https://docs.uipath.com/ixp/automation-cloud/latest/release-notes",
                "label": "Unstructured & Complex Documents",
            },
        ],
    },
    {
        "name": "Maestro",
        "github_folder": "maestro/automation-cloud/latest/release-notes",
        "docs_url_base": "https://docs.uipath.com/maestro/automation-cloud/latest/release-notes",
        "rn_text": "Maestro release notes",
    },
    {
        "name": "Orchestrator",
        "github_folder": "orchestrator/automation-cloud/latest/release-notes",
        "docs_url_base": "https://docs.uipath.com/orchestrator/automation-cloud/latest/release-notes",
        "rn_text": "Orchestrator release notes",
    },
    {
        "name": "Process Mining",
        "github_folder": "process-mining/automation-cloud/latest/release-notes",
        "docs_url_base": "https://docs.uipath.com/process-mining/automation-cloud/latest/release-notes",
        "rn_text": "Process Mining release notes",
    },
    {
        "name": "Solutions",
        "github_folder": "solutions-management/automation-cloud/latest/release-notes",
        "docs_url_base": "https://docs.uipath.com/solutions-management/automation-cloud/latest/release-notes",
        "rn_text": "Solutions release notes",
    },
    {
        "name": "Studio Web",
        "github_folder": "studio-web/automation-cloud/latest/release-notes",
        "year_anchor_tmpl": "release-notes-{year}",
        "docs_url_base": "https://docs.uipath.com/studio-web/automation-cloud/latest/release-notes",
        "rn_text": "Studio Web release notes",
    },
    {
        "name": "Task Mining",
        "github_folder": "task-mining/automation-cloud/latest/release-notes",
        "docs_url_base": "https://docs.uipath.com/task-mining/automation-cloud/latest/release-notes",
        "rn_text": "Task Mining release notes",
    },
    {
        "name": "Test Manager",
        "github_folder": "test-manager/automation-cloud/latest/release-notes",
        "year_anchor_tmpl": "test-manager-cloud-release-notes-{year}",
        "docs_url_base": "https://docs.uipath.com/test-manager/automation-cloud/latest/release-notes",
        "rn_text": "Test Manager release notes",
    },
]


# ─── Agent input / output ─────────────────────────────────────────────────────
class Input(BaseModel):
    start_date: str = ""             # Format: "YYYY-MM-DD". If omitted, auto-computes to today - 13 days.
    end_date: str = ""               # Format: "YYYY-MM-DD". If omitted, auto-computes to today.
    slack_channel: str = "C0518M5VAPR"  # Defaults to #team-docs.

class Output(BaseModel):
    confluence_url: str
    products_updated: int


# ─── Date utilities ───────────────────────────────────────────────────────────

def get_months_in_range(start: datetime, end: datetime) -> list:
    """Return list of {name, year} dicts for all months covered by [start, end]."""
    months = []
    d = datetime(start.year, start.month, 1)
    while d <= end:
        months.append({"name": d.strftime("%B").lower(), "year": d.year})
        if d.month == 12:
            d = datetime(d.year + 1, 1, 1)
        else:
            d = datetime(d.year, d.month + 1, 1)
    return months


def filter_by_date_range(text: str, start: datetime, end: datetime) -> str:
    """
    Keep only sections whose date heading falls within [start, end].
    Date headings look like "March 2, 2026" or "March 18, 2026".
    If no date headings are found, returns text as-is.
    """
    DATE_RE = re.compile(
        r'\b(January|February|March|April|May|June|July|August|September|October|November|December)'
        r'\s+(\d{1,2}),?\s+(20\d{2})\b',
        re.IGNORECASE,
    )

    matches = list(DATE_RE.finditer(text))
    if not matches:
        return text

    sections = []
    for i, m in enumerate(matches):
        date = datetime.strptime(f"{m.group(1)} {m.group(2)} {m.group(3)}", "%B %d %Y")
        section_start = m.start()
        section_end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        sections.append({"date": date, "content": text[section_start:section_end]})

    filtered = [s for s in sections if start <= s["date"] <= end]
    if not filtered:
        return ""
    return "\n\n".join(s["content"] for s in filtered)


# ─── 1. Fetch release notes from GitHub ──────────────────────────────────────

def fetch_from_github(path: str, github_token: str) -> str:
    """Fetch raw file content from the GitHub repo. Returns '' on any failure."""
    try:
        resp = requests.get(
            f"{GITHUB_API_BASE}/{path}",
            headers={
                "Authorization": f"token {github_token}",
                "Accept": "application/vnd.github.v3.raw",
            },
            timeout=30,
        )
        if resp.status_code == 200:
            return resp.text
        if resp.status_code != 404:
            print(f"      ⚠ GitHub {resp.status_code} for {path}")
        return ""
    except Exception as e:
        print(f"      ⚠ GitHub fetch error for {path}: {e}")
        return ""


def _monthly_segment(year_anchor_tmpl: str, month_name: str, year: int) -> str:
    """
    Derive the filename segment (without .md) for a given month/year.

    "{year}"                                  → "may-2026"
    "cm-{year}"                               → "cm-may-2026"
    "{year}-inventory-management"             → "may-2026-inventory-management"
    "release-notes-{year}"                    → "may-2026"   (ignored prefix)
    "test-manager-cloud-release-notes-{year}" → "may-2026"   (ignored prefix)
    """
    anchor = year_anchor_tmpl.format(year=year)
    pm = re.match(r'^(.+-)(\d{4})$', anchor)
    ys = re.match(r'^(\d{4})(-.+)?$', anchor)
    if pm and not any(anchor.startswith(p) for p in _IGNORED_YEAR_ANCHOR_PREFIXES):
        return f"{pm.group(1)}{month_name}-{year}"
    elif ys:
        return f"{month_name}-{year}{ys.group(2) or ''}"
    else:
        return f"{month_name}-{year}"


def fetch_github_chapter(
    github_folder: str,
    year_anchor_tmpl: str,
    months: list,
    start: datetime,
    end: datetime,
    github_token: str,
) -> dict:
    """
    Fetch and date-filter content for one product chapter from GitHub.
    Tries each monthly file first; falls back to year-anchor file(s) if none exist.
    Returns {"text": str, "months_fetched": list} where months_fetched contains
    only months that had actual in-range content (used for precise link generation).
    """
    combined = ""
    any_success = False
    months_fetched = []

    for m in months:
        path = f"{github_folder}/{_monthly_segment(year_anchor_tmpl, m['name'], m['year'])}.md"
        text = fetch_from_github(path, github_token)
        if not text:
            continue
        any_success = True
        filtered = filter_by_date_range(text, start, end)
        print(f"      → {path}: {len(text)} chars raw, {len(filtered)} in-range")
        if filtered:
            combined += ("\n\n" if combined else "") + filtered
            months_fetched.append(m)

    if not any_success:
        # Fall back to the year-anchor file — one per unique year covered by the range.
        for year in dict.fromkeys(m["year"] for m in months):
            path = f"{github_folder}/{year_anchor_tmpl.format(year=year)}.md"
            text = fetch_from_github(path, github_token)
            if text:
                filtered = filter_by_date_range(text, start, end)
                print(f"      → {path} (year anchor): {len(text)} chars raw, {len(filtered)} in-range")
                if filtered:
                    combined += ("\n\n" if combined else "") + filtered

    return {"text": combined, "months_fetched": months_fetched}


def fetch_all_products(
    products: list,
    start_date: datetime,
    end_date: datetime,
    github_token: str,
) -> list:
    """
    Fetch and date-filter GitHub Markdown for every product.
    Returns list of {product, scraped_urls, text} dicts.
    Each scraped_urls entry: {label, url (docs base), year_anchor_tmpl} for email link generation.
    """
    months = get_months_in_range(start_date, end_date)
    months_str = ", ".join(f"{m['name']}-{m['year']}" for m in months)
    print(f"  Months to look for: {months_str}")

    results = []
    for i, product in enumerate(products):
        print(f"\n  [{i + 1}/{len(products)}] Fetching: {product['name']}")
        try:
            year_anchor_tmpl = product.get("year_anchor_tmpl", "{year}")
            primary_label = product.get("url_label", product["name"])

            primary = fetch_github_chapter(
                product["github_folder"], year_anchor_tmpl,
                months, start_date, end_date, github_token,
            )
            scraped_urls = [{
                "label": primary_label,
                "url": product["docs_url_base"],
                "year_anchor_tmpl": year_anchor_tmpl,
                "months_fetched": primary["months_fetched"],
            }]
            combined_text = primary["text"]

            for extra_cfg in product.get("extra_github", []):
                extra_tmpl = extra_cfg.get("year_anchor_tmpl", "{year}")
                extra_result = fetch_github_chapter(
                    extra_cfg["github_folder"], extra_tmpl,
                    months, start_date, end_date, github_token,
                )
                if extra_result["text"]:
                    combined_text += "\n\n" + extra_result["text"]
                scraped_urls.append({
                    "label": extra_cfg["label"],
                    "url": extra_cfg["docs_url_base"],
                    "year_anchor_tmpl": extra_tmpl,
                    "months_fetched": extra_result["months_fetched"],
                })

            results.append({
                "product": product["name"],
                "scraped_urls": scraped_urls,
                "text": combined_text,
            })
        except Exception as e:
            print(f"    WARNING: {e}")
            results.append({
                "product": product["name"],
                "scraped_urls": [{
                    "label": product.get("url_label", product["name"]),
                    "url": product["docs_url_base"],
                    "year_anchor_tmpl": product.get("year_anchor_tmpl", "{year}"),
                }],
                "text": "",
            })

    return results


# ─── 2. Summarise with Claude ──────────────────────────────────────────────────

async def generate_summaries(
    scraped_results: list,
    start_date: datetime,
    end_date: datetime,
    anthropic_api_key: str,
) -> str:
    """Call Claude API to generate email body text. Returns raw markdown string."""

    def fmt_date(d: datetime) -> str:
        return d.strftime("%B %-d, %Y") if hasattr(d, "strftime") else str(d)

    usable = [r for r in scraped_results if len(r["text"].strip()) > 200]
    if not usable:
        return ""

    months = get_months_in_range(start_date, end_date)

    def build_chapter_links(scraped_urls: list) -> str:
        lines = []
        for entry in scraped_urls:
            docs_base = entry["url"]
            tmpl = entry.get("year_anchor_tmpl", "{year}")
            fetched = entry.get("months_fetched") or []
            if fetched:
                # Emit [Month Year](url) links for each month with in-range content.
                month_links = []
                for m in fetched:
                    seg = _monthly_segment(tmpl, m["name"], m["year"])
                    url = f"{docs_base}/{seg}"
                    label = f"{m['name'].capitalize()} {m['year']}"
                    month_links.append(f"[{label}]({url})")
                lines.append(f"{entry['label']}: {' | '.join(month_links)}")
            else:
                # Fallback: year-anchor URL(s).
                year_links = []
                for year in dict.fromkeys(m["year"] for m in months):
                    url = f"{docs_base}/{tmpl.format(year=year)}"
                    year_links.append(f"[{year}]({url})")
                lines.append(f"{entry['label']}: {' | '.join(year_links)}")
        return "\n".join(lines)

    combined = "\n\n---\n\n".join(
        f"=== {r['product']} ===\nRelease notes links:\n{build_chapter_links(r['scraped_urls'])}\n\n{r['text']}"
        for r in usable
    )

    start_fmt = start_date.strftime("%B %d, %Y").replace(" 0", " ")
    end_fmt = end_date.strftime("%B %d, %Y").replace(" 0", " ")

    system_prompt = """You are preparing a bi-weekly Automation Cloud Release Notes email for UiPath customers.

CRITICAL RULES — read carefully before writing anything:
1. Output ONLY sections for products explicitly listed as "=== Product Name ===" in the scraped content. Do NOT invent new sections, do NOT merge products, do NOT create cross-product sections (e.g. no "Data Residency" or "United Arab Emirates" as a standalone section).
2. Process each product section INDEPENDENTLY using only that product's own scraped text.
3. The Automation Cloud Administration page may contain a digest table referencing other products — use it ONLY for the Automation Cloud Administration entry. Do not use it to skip or alter other products' entries.
4. CRITICAL — Active voice only: every bullet must use active voice. Never use passive voice constructions (e.g. NOT "X was added", "X is now available", "X has been introduced" — instead write "X adds support for…", "X supports…", "X introduces…").
5. CRITICAL — Never use the word "now" anywhere in the output. This rule has no exceptions.
6. Data residency / new country onboarding rules:
   a. Mention country onboarding ONLY in the Automation Cloud Administration section, as a single bullet that lists ALL products being onboarded to that country (e.g. "Automation Cloud expands data residency to the United Arab Emirates for [product A], [product B], and [product C].").
   b. Do NOT add a country-onboarding bullet to any individual product section — even if that product's own release notes mention it. This includes IXP: if IXP's scraped content mentions Switzerland or any other country onboarding, do NOT include it in the IXP section — instead include it in the Automation Cloud Administration section bullet.
   c. Never mention onboarding to Dedicated or Automation Cloud Public Sector.
7. Do NOT skip any feature update or improvement — this includes developer-facing improvements, tooling changes, workflow-building enhancements, and UX improvements. Only skip: bug fixes, known issues, internal-only changes, deprecation notices, and minor UX tweaks such as improved error messages or internal diagnostic improvements that do not meaningfully change what customers can do or see.
8. ORDERING — Automation Cloud Administration must ALWAYS appear first, regardless of alphabetical order. All remaining products must follow in strict alphabetical order.
9. CUSTOMER BENEFIT FOCUS — Write bullets from the customer's perspective. Focus on what customers can do or the benefit they get, not on describing the UI or feature mechanics. Address the reader directly where natural (e.g. "You can configure…", "You get faster…", "This lets you…"). Ask yourself: "Why does this matter to the customer?" and answer that in the bullet.
10. OMIT EMPTY SECTIONS — If a product's scraped content contains NO updates that meet the inclusion criteria (i.e. everything is a bug fix, known issue, or internal-only change), do NOT output a section for that product at all. Only include products that have at least one qualifying bullet to write.
11. PREVIEW WORDING — Never use the phrase "public preview". Use "preview" only.
12. AUTOMATION CLOUD ROBOTS — The Automation Cloud Robots release notes are embedded inside the Orchestrator release notes page. ACR-specific updates are always explicitly marked with a heading that says "Automation Cloud Robots". Only include content under the ACR section if the scraped text contains such an explicit heading. Do NOT include general Orchestrator content under ACR — even if it appears in the same scraped page. If no "Automation Cloud Robots" heading exists in the scraped text, omit the ACR section entirely. The "See the" line for this section must always say "See the [Orchestrator release notes](url)", not "Automation Cloud Robots release notes".
13. INDUSTRY & DEPARTMENT SOLUTIONS — Content from the Financial Services Solutions, Supply Chain & Retail Solutions, and Healthcare Solutions chapters must be combined under a single "**Industry & Department Solutions**" heading. Do not create separate sections per chapter.
   a. Write one flat bullet list covering all qualifying updates across all three chapters.
   b. For the "See the" lines, identify which individual sub-products (e.g. "Medical Record Summarization", "Loan Setup", "Inventory Management") had qualifying updates in this payload. Link each sub-product name to the URL of its parent chapter, which is listed in the Release notes links section.
   c. If only one sub-product had updates: See the [Sub-product Name release notes](chapter_url).
   d. If multiple sub-products had updates, list each on its own line: See the [Sub-product A release notes](url). / See the [Sub-product B release notes](url).
   e. If no qualifying updates exist across any of the three chapters, omit the section entirely.

For each product, write one bullet per qualifying feature or improvement — do NOT combine unrelated features into a single bullet. Completeness takes priority: include ALL qualifying entries even if that means more than 3 bullets. Only combine items into one bullet if they are directly related (e.g. two performance improvements to the same workflow).
• One sentence per bullet, shorter than the original source text.
• Include: new features, significant improvements, breaking changes, regional availability expansions (handled per rule 6 above). Prioritise new features and user-facing improvements over minor technical or developer-facing changes.
• Skip: bug fixes, known issues, internal-only changes, deprecation notices, minor UX tweaks such as improved error messages or diagnostic improvements that do not meaningfully change what customers can do, activity or feature renames (even across multiple connectors), warning banners and informational guidance panels added to the UI, and per-tier entitlement quota or usage-limit details (if a feature's availability is the news, state it in one sentence without tier-by-tier breakdowns).
• When referencing a connector feature that involves a specific activity, always name the activity (e.g. "in the List Records activity"), not just the object type.
• Lead with the customer benefit or action, not the feature name — e.g. instead of "A new bulk action button has been added", write "You can manage multiple items at once with the new bulk action support."
• Keep sentences short and easy to scan — aim for 20 words or fewer per bullet. If a sentence runs long, split it or cut the least important detail.
• When a feature is newly available on a plan or with specific entitlements, state availability in one sentence. Do not list per-tier quotas, usage limits, or plan-by-plan comparisons.
• Avoid complex or nested sentence structures. One idea per bullet, one clause per sentence.
• No "Feature title: description" format — just the single summary sentence.
• No sub-sections, no extra headers — flat bullet list only under each product heading.
• No dashes or hyphens as clause connectors inside a bullet. If two clauses need separating, write two sentences or cut the weaker clause.
• No parenthetical content. Do not add clarifications, caveats, or qualifiers in parentheses (e.g. do not write "for Document Understanding (stops new jobs at the limit)"). State only what is necessary in plain prose.
• Role names are lowercase: write "organization administrators" and "tenant administrators", not "Organization Administrators" or "Tenant Administrators".
• "Automation Cloud Robots (within Orchestrator RN)" → label as "Automation Cloud Robots" in output.

Release notes links — end each product section as follows:
• Each product's "Release notes links" field lists one or more chapters. Each chapter has one or more month-labeled links in [Month Year](url) format.
• Single chapter, one month: See the [Action Center release notes for May 2026](url).
• Single chapter, two months: See the [Action Center release notes for May 2026](url1) and [June 2026](url2).
• Multiple chapters, one line per chapter:
    See the [Communications Mining release notes for May 2026](url).
    See the [Unstructured & Complex Documents release notes for June 2026](url).
• Multiple chapters where a chapter spans two months:
    See the [Communications Mining release notes for May 2026](url1) and [June 2026](url2).
    See the [Unstructured & Complex Documents release notes for June 2026](url).
• Never use bare URLs. Always hyperlink the month label or the full phrase as shown above.

14. POSSESSIVES — Never form possessives with product names. Do not write "Orchestrator's new feature", "Automation Hub's dashboard", or "IXP's model". Rephrase instead: "a new Orchestrator feature", "the Automation Hub dashboard", "the IXP model". Possessives for the reader ("your workflows", "your organization") are acceptable.
15. PREFERRED PHRASING — Use "lets you" not "allows you to". Never use "simply", "just", "easily", or "quickly" — they are patronizing. Never use vague quantifiers: "many", "several", "often", "sometimes", "usually", "frequently" — use specific language or omit entirely.
16. ABBREVIATIONS — Do not use "e.g.", "i.e.", or "etc." — write "for example", "that is", or list items explicitly.

CRITICAL OUTPUT RULE: Begin your response IMMEDIATELY with the first product section heading. Do NOT output any reasoning, analysis, planning, checklist, thinking, preamble, or explanation of decisions before or after the product sections. Do not explain which products you are skipping or why. The output must contain ONLY the formatted product sections — nothing else.

Output format:

**[Product Name]**
• [Customer-benefit-focused summary sentence.]
• [Customer-benefit-focused summary sentence.]
See the [Product Name release notes](url)."""

    user_prompt = f"""The content below has already been pre-filtered to entries dated {start_fmt} – {end_fmt} only. Do not re-filter by date. Summarise everything present.

---
SCRAPED CONTENT (already date-filtered):

{combined}"""

    client = anthropic.AsyncAnthropic(api_key=anthropic_api_key)
    response = await client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=4000,
        temperature=0.3,
        system=system_prompt,
        messages=[{"role": "user", "content": user_prompt}],
    )

    return response.content[0].text.strip()


# ─── 3. Confluence page creation ──────────────────────────────────────────────

def build_confluence_content_adf(
    email_body: str,
    start_date: datetime,
    end_date: datetime,
) -> str:
    """
    Build Confluence page body as Atlassian Document Format (ADF) JSON string.
    Required for live pages (subtype: live).
    """
    send_date = end_date + timedelta(days=1)
    link_re = re.compile(r'\[([^\]]+)\]\(([^)]+)\)')

    def p(*content_nodes):
        return {"type": "paragraph", "content": list(content_nodes)}

    def t(text_str, bold=False, link_url=None):
        node = {"type": "text", "text": text_str}
        marks = []
        if bold:
            marks.append({"type": "strong"})
        if link_url:
            marks.append({"type": "link", "attrs": {"href": link_url}})
        if marks:
            node["marks"] = marks
        return node

    def empty_p():
        return {"type": "paragraph", "content": [{"type": "text", "text": " "}]}

    def bullet_list(items):
        return {
            "type": "bulletList",
            "content": [
                {
                    "type": "listItem",
                    "content": [{"type": "paragraph", "content": [{"type": "text", "text": item}]}],
                }
                for item in items
            ],
        }

    nodes = []

    nodes.append(p(t("Send date (internal use): ", bold=True), t(send_date.strftime("%B %d, %Y"))))
    nodes.append(p(t("Payload (internal use): ", bold=True), t(f"{start_date.strftime('%B %d')} – {end_date.strftime('%B %d, %Y')}")))
    nodes.append(p(t("Email subject: ", bold=True), t(f"UiPath {end_date.strftime('%B %Y')} Automation Cloud Release Notes")))
    nodes.append(empty_p())
    nodes.append(p(t(end_date.strftime("%B %Y"), bold=True)))
    nodes.append(p(t("UiPath Automation Cloud™ Release Notes", bold=True)))
    nodes.append(p(t("Hi [subscriber_name].")))
    nodes.append(p(t("Here are the Automation Cloud™ highlights from the past two weeks.")))
    nodes.append(empty_p())

    lines = email_body.splitlines()
    i = 0
    while i < len(lines):
        stripped = lines[i].strip()
        i += 1

        if not stripped or stripped == "---":
            continue

        if stripped.startswith("**") and stripped.endswith("**"):
            product_name = stripped.strip("*").strip()
            nodes.append(p(t(product_name, bold=True)))

            bullets = []
            while i < len(lines) and (lines[i].strip().startswith("• ") or lines[i].strip().startswith("- ")):
                bullets.append(lines[i].strip()[2:].strip())
                i += 1
            if bullets:
                nodes.append(bullet_list(bullets))

            while i < len(lines):
                see = lines[i].strip()
                i += 1
                if not see or see == "---":
                    continue
                if see.lower().startswith("see the "):
                    matches = list(link_re.finditer(see))
                    if matches:
                        see_nodes = [t("See the ")]
                        for j, m in enumerate(matches):
                            if j > 0:
                                see_nodes.append(t(" and "))
                            see_nodes.append(t(m.group(1), link_url=m.group(2)))
                        see_nodes.append(t("."))
                        nodes.append(p(*see_nodes))
                    else:
                        nodes.append(p(t(see)))
                    nodes.append(empty_p())
                    break
                else:
                    i -= 1
                    break

    nodes.append(p(t("ⓘ We release product updates using a staged rollout approach, so it might take a few days until some updates reach you.")))

    return json.dumps({"type": "doc", "version": 1, "content": nodes})


def create_confluence_page(
    email_body: str,
    start_date: datetime,
    end_date: datetime,
    email: str,
    api_token: str,
) -> str:
    """Create a new live child page under the template page. Returns the page URL."""
    credentials = base64.b64encode(f"{email}:{api_token}".encode()).decode()
    headers = {
        "Authorization": f"Basic {credentials}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    title = (
        f"Cloud RN Email – "
        f"{start_date.strftime('%B %d')} – {end_date.strftime('%B %d, %Y')}"
    )
    content = build_confluence_content_adf(email_body, start_date, end_date)

    payload = {
        "type": "page",
        "subtype": "live",
        "status": "current",
        "title": title,
        "ancestors": [{"id": CONFLUENCE_PARENT_PAGE_ID}],
        "space": {"key": "EOPS"},
        "body": {
            "atlas_doc_format": {
                "value": content,
                "representation": "atlas_doc_format",
            }
        },
    }

    resp = None
    for attempt in range(1, 20):
        resp = requests.post(
            f"{CONFLUENCE_BASE_URL}/rest/api/content",
            headers=headers,
            json=payload,
        )
        if resp.status_code == 400 and "title already exists" in resp.text:
            payload["title"] = f"{title} ({attempt})"
            continue
        if not resp.ok:
            print(f"  Confluence error response: {resp.text}")
            resp.raise_for_status()
        break
    else:
        raise RuntimeError("Could not create Confluence page after 19 attempts — all title variants already exist.")

    page_id = resp.json()["id"]
    return f"{CONFLUENCE_BASE_URL}/spaces/EOPS/pages/{page_id}"


# ─── 4. Slack notification ────────────────────────────────────────────────────

def send_slack_notification(
    token: str,
    channel: str,
    start_date: datetime,
    end_date: datetime,
    products_with_updates: int,
    confluence_url: str,
):
    send_date = end_date + timedelta(days=1)
    message = (
        f":newspaper: *The Cloud Release Notes email draft is ready!*\n"
        f"*Payload:* {start_date.strftime('%B %d')} – {end_date.strftime('%B %d, %Y')}\n"
        f"*Send date:* {send_date.strftime('%B %d, %Y')}\n"
        f"*Products with updates:* {products_with_updates}\n"
        f"*Review the draft:* <{confluence_url}|Open in Confluence>\n\n"
        f"Product writers, please review the draft by *5 PM today.*"
    )
    resp = requests.post(
        "https://slack.com/api/chat.postMessage",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        json={"channel": channel, "text": message},
    )
    resp.raise_for_status()
    result = resp.json()
    if not result.get("ok"):
        raise RuntimeError(f"Slack error: {result.get('error')}")


# ─── Entry point ──────────────────────────────────────────────────────────────

async def main(input: Input) -> Output:
    uipath_client = UiPath()

    slack_token = uipath_client.assets.retrieve("SlackBotToken", folder_path="CloudRNEmail").value
    confluence_email = uipath_client.assets.retrieve("ConfluenceEmail", folder_path="CloudRNEmail").value
    confluence_token = uipath_client.assets.retrieve("ConfluenceApiToken", folder_path="CloudRNEmail").value
    anthropic_api_key = uipath_client.assets.retrieve("AnthropicApiKey", folder_path="CloudRNEmail").value
    github_token = (
        os.environ.get("GITHUB_TOKEN")
        or uipath_client.assets.retrieve("GithubToken", folder_path="CloudRNEmail").value
    )

    if input.start_date and input.end_date:
        start_date = datetime.strptime(input.start_date, "%Y-%m-%d")
        end_date = datetime.strptime(input.end_date, "%Y-%m-%d")
    else:
        end_date = datetime.today().replace(hour=0, minute=0, second=0, microsecond=0)
        start_date = end_date - timedelta(days=13)
        anchor = datetime(2026, 5, 27)
        if (end_date - anchor).days % 14 != 0:
            print(f"Skipping — {end_date.strftime('%Y-%m-%d')} is not a trigger Wednesday.")
            return Output(confluence_url="", products_updated=0)

    print(
        f"\n=== Cloud RN Email Agent ===\n"
        f"Payload: {start_date.strftime('%B %d')} – {end_date.strftime('%B %d, %Y')}\n"
        f"Send date: {(end_date + timedelta(days=1)).strftime('%B %d, %Y')}\n"
    )

    # Step 1: Fetch from GitHub
    print("Step 1/4 — Fetching release notes from GitHub...")
    scraped_results = fetch_all_products(PRODUCTS, start_date, end_date, github_token)
    with_content = [r for r in scraped_results if len(r["text"]) > 200]
    no_content = [r for r in scraped_results if len(r["text"]) == 0]
    print(f"\n  Products with in-range content: {len(with_content)} / {len(scraped_results)}")
    if no_content:
        print(f"  Products with no in-range entries: {', '.join(r['product'] for r in no_content)}")

    if not with_content:
        print("No updates found for any product in this date range. Exiting.")
        return Output(confluence_url="", products_updated=0)

    # Step 2: Generate email body with Claude
    print("\nStep 2/4 — Generating email content with Claude...")
    email_body = await generate_summaries(scraped_results, start_date, end_date, anthropic_api_key)
    if not email_body:
        print("Claude returned empty content. Exiting.")
        return Output(confluence_url="", products_updated=0)

    products_updated = sum(1 for line in email_body.splitlines() if line.strip().startswith("**") and line.strip().endswith("**"))
    print(f"  Claude generated content for ~{products_updated} products.\n")

    # Step 3: Create Confluence page
    print("Step 3/4 — Creating Confluence page...")
    confluence_url = create_confluence_page(
        email_body, start_date, end_date, confluence_email, confluence_token
    )
    print(f"  Page created: {confluence_url}\n")

    # Step 4: Notify via Slack
    print("Step 4/4 — Sending Slack notification...")
    send_slack_notification(
        slack_token, input.slack_channel, start_date, end_date,
        products_updated, confluence_url,
    )
    print("  Slack notification sent.\n")

    print("=== Done! ===")
    return Output(confluence_url=confluence_url, products_updated=products_updated)
