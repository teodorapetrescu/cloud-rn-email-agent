# Cloud RN Email Agent

A Python UiPath Coded Agent that automates a bi-weekly product release notes email for a tech writing team. Built on UiPath Orchestrator with Claude (Anthropic) as the AI backbone.

Replaces a 2–3 hour manual task per sprint with a fully automated pipeline that runs in ~3 minutes.

---

## What it does

| Step | What happens |
|---|---|
| **1. Fetch** | Reads release notes for 23 products from a GitHub content repo, filtered to the sprint date range. Content is available as soon as a PR merges — before it goes live on the docs site. |
| **2. Generate** | Calls Claude (claude-sonnet-4-6) with 16 editorial rules to produce a structured, on-brand email draft. |
| **3. Publish** | Creates a live Confluence page under the configured parent page for human review. |
| **4. Notify** | Sends a Slack message with the Confluence draft link, product count, and payload dates. |

A built-in bi-weekly gate means you can set a **weekly** Orchestrator trigger and the agent handles its own scheduling — running every 14 days without extra configuration. Off-weeks complete in ~3 seconds with no output.

---

## Tech stack

- **Runtime:** UiPath Coded Agent (Python), deployed to UiPath Orchestrator
- **AI:** Anthropic Claude (`claude-sonnet-4-6`) via the `anthropic` SDK
- **Content source:** GitHub REST API
- **Integrations:** Confluence Cloud REST API, Slack Bot API
- **Package manager:** [uv](https://docs.astral.sh/uv/)

---

## Setup

### Prerequisites

- UiPath Orchestrator instance with a dedicated folder for the agent
- Anthropic API key
- GitHub fine-grained PAT (Contents: Read-only on your docs content repo)
- Confluence API token
- Slack Bot token

### 1. Store credentials as Orchestrator assets

Create the following assets in your Orchestrator agent folder:

| Asset name | Type | Description |
|---|---|---|
| `AnthropicApiKey` | Text | Anthropic API key |
| `GithubToken` | Credential | Fine-grained PAT for your docs content repo |
| `ConfluenceEmail` | Text | Confluence account email |
| `ConfluenceApiToken` | Text | Confluence API token |
| `SlackBotToken` | Text | Slack bot token |

### 2. Set environment variables

The agent reads these from your environment (or `.env` file for local runs):

| Variable | Description | Example |
|---|---|---|
| `CONFLUENCE_BASE_URL` | Your Confluence base URL | `https://your-org.atlassian.net/wiki` |
| `CONFLUENCE_PARENT_PAGE_ID` | Page ID where draft pages will be created | `12345678` |
| `GITHUB_REPO` | Your docs content repo | `your-org/your-docs-repo` |

### 3. Configure the product list

Update the `PRODUCTS` list in `main.py` to match your content repo's folder structure. Each entry maps a product name to its GitHub folder path and public docs URL.

### 4. Run locally

```bash
# Copy and fill in your Slack channel ID
cp input.example.json input.json

# Authenticate with Orchestrator
uv run uipath auth

# Run
uv run uipath run main --file input.json
```

### 5. Deploy to Orchestrator

Package and upload to your Orchestrator instance, then set a weekly Wednesday time trigger with blank `start_date` and `end_date`. See [TRIGGER-SETUP.md](TRIGGER-SETUP.md) for full configuration steps.

---

## How the bi-weekly gate works

When run without explicit dates, the agent:
1. Auto-computes `start_date = today − 13 days`, `end_date = today`
2. Checks whether today falls on a 14-day boundary from the configured anchor date
3. If not a trigger week → exits in ~3 seconds, logs the skip reason
4. If a trigger week → runs the full pipeline

To bypass the gate (e.g. for a manual run over a specific payload), pass `start_date` and `end_date` explicitly in `input.json`.

---

## Editorial rules

The Claude prompt enforces 16 rules sourced from the team's style guide:

- Active voice only — never "was added" or "is now available"
- No "now"; no "public preview" (use "preview")
- Automation Cloud Administration section always first, then alphabetical by product
- No product-name possessives ("the Orchestrator" not "Orchestrator's")
- "lets you" not "allows you to"; no "simply/just/easily/quickly"
- No vague quantifiers; no Latin abbreviations (e.g., no "e.g." or "i.e.")
- Link format: _See the [Product release notes for Month Year](url)._

Adapt these to your team's style guide in the `generate_summaries()` function.

---

## Version history

| Version | Date | What changed |
|---|---|---|
| v1.2.1 | June 2026 | Automated Orchestrator scheduling; precise month-only links; month-labeled "See the" format |
| v1.2.0 | June 2026 | GitHub as content source (replaces live docs site); corrected 7 product paths; year-agnostic product list; Supply Chain & Retail expanded to 3 sub-products; 3 new grammar rules |
| v1.1.0 | May 2026 | Replaced Playwright scraper with HTTP Markdown fetching; added Confluence page creation and Slack notification |
| v1.0.0–v1.0.9 | April 2026 | Initial release — Playwright-based scraper, 22 products, text output only |
