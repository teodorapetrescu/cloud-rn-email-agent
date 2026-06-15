# Orchestrator Trigger Setup — Cloud RN Email Agent

## Prerequisites

- Agent v1.2.1 is uploaded and active in Orchestrator
- All required credential assets exist in your Orchestrator folder (see README)

---

## Step 1 — Create the time trigger

1. Go to your Orchestrator instance → your agent folder → **Automations** → **Triggers**
2. Select **Add** → **Time Trigger**

---

## Step 2 — Configure the trigger

| Field | Value |
|---|---|
| **Name** | `Cloud RN Email – Weekly` |
| **Process** | `cloud-rn-email-agent` |
| **Schedule** | Weekly |
| **Day** | Wednesday |
| **Time** | `07:00 AM` (or your preferred morning time) |

---

## Step 3 — Set input arguments

In the **Input Arguments** section, configure as follows:

| Argument | Value |
|---|---|
| `start_date` | *(leave blank)* |
| `end_date` | *(leave blank)* |
| `slack_channel` | Your validation Slack channel ID |

> Leaving `start_date` and `end_date` blank tells the agent to auto-compute the sprint dates (today − 13 days → today) and apply the bi-weekly gate. It will skip automatically on off-Wednesdays.

> Use a test/validation channel for the first few runs before switching to your full team channel.

---

## Step 4 — Save and validate

Select **Save**. The trigger is now active.

For the first live run:
- The agent will run fully and post the draft to your validation channel
- Review the Confluence page linked in the Slack message
- Verify the content, dates, and product list look correct

---

## Step 5 — Switch to your team channel

Once the first run looks good:

1. Go to **Triggers** → open `Cloud RN Email – Weekly`
2. In Input Arguments, update `slack_channel` to your team's Slack channel ID
3. Save

---

## Trigger cadence reference

The agent runs every 14 days from the configured anchor date. With a weekly Wednesday trigger and the built-in bi-weekly gate:

| Week | What happens |
|---|---|
| Week 1 (anchor) | Agent runs fully — fetches, generates draft, posts to Confluence + Slack |
| Week 2 | Agent skips in ~3 seconds — logs "Skipping — not a trigger Wednesday" |
| Week 3 | Agent runs fully again |
| … | Repeats every 14 days |

---

## Manual runs

To run outside the schedule (e.g. for a specific payload), start the job manually and fill in:

| Argument | Value |
|---|---|
| `start_date` | First day of sprint (YYYY-MM-DD) |
| `end_date` | Last day of sprint (YYYY-MM-DD) |
| `slack_channel` | Your Slack channel ID |

Providing explicit dates bypasses the bi-weekly gate and runs immediately.
