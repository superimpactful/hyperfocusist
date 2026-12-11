# Hyperfocusist

> **Project:** The Buildery · **Universe:** 2-Impact · **Space:** Specific Projects · **Owner:** Claudia · **Machine:** GLITCH

A Todoist extension that adds **Hyperfocus** attributes to your tasks for enhanced prioritization using an Eisenhower-matrix inspired system with more granularity.

## Features

- **Urgency Levels**: Automatically calculated from due dates (Maximum, High, Medium, Low, None)
- **Sections**: Tasks are grouped into DO, Queue, Review, Review/Ignore, or New based on priority and urgency
- **Scores**: Fine-grained 1-8 scoring within each section for precise prioritization
- **Auto-sync**: Keep labels updated via daemon mode or webhooks
- **Filterable**: Use Todoist filters to view tasks by Hyperfocus attributes

## How It Works

### Urgency (Based on Due Date)

| Due Date | Urgency |
|----------|---------|
| Past or today | Maximum |
| 1-7 days away | High |
| 8-14 days away | Medium |
| 15-30 days away | Low |
| 30+ days or no date | None |

### Sections (Based on Priority + Urgency)

| Section | Criteria | Action |
|---------|----------|--------|
| **DO** | High/Top Priority + High/Maximum Urgency | Act now |
| **Queue** | High/Top Priority + Medium/Low/None Urgency | Schedule for later |
| **Review** | Medium/Low Priority + High/Maximum Urgency | Delegate or reconsider |
| **Review/Ignore** | Medium/Low Priority + Medium/Low/None Urgency | Eliminate or defer |
| **New** | No priority + No due date | Needs processing |

### Scoring

Tasks receive a score from 1-8 within their section (lower = higher priority):

**DO Section (1-6):**
- 1: Maximum urgency + Top priority
- 2: Maximum urgency + High priority
- 3: High urgency + Top priority
- 4: High urgency + High priority
- 5: Medium urgency + Top priority
- 6: Medium urgency + High priority

**Queue Section (1-4):**
- 1: Low urgency + Top priority
- 2: Low urgency + High priority
- 3: None urgency + Top priority
- 4: None urgency + High priority

**Review Section (1-2):**
- 1: Maximum/High urgency + Medium priority
- 2: Maximum/High urgency + Low priority

**Review/Ignore Section (3-8):**
- 3-8: Based on urgency and priority combinations

## Installation

```bash
pip install hyperfocusist

# For webhook support (real-time updates)
pip install hyperfocusist[webhook]
```

## Configuration

Set your Todoist API token:

```bash
# Option 1: Environment variable
export TODOIST_API_TOKEN=your_token_here

# Option 2: .env file
echo "TODOIST_API_TOKEN=your_token_here" > .env
```

Get your API token from: https://todoist.com/app/settings/integrations/developer

## Usage

### Sync Tasks

Sync Hyperfocus attributes to all your tasks:

```bash
# Sync all tasks
hyperfocusist sync

# Force update all tasks (even unchanged ones)
hyperfocusist sync --force

# Dry run (show what would change)
hyperfocusist sync --dry-run

# Sync only a specific project
hyperfocusist sync --project PROJECT_ID
```

### View Tasks

```bash
# Show top 10 priority tasks
hyperfocusist top

# Show top 20 tasks
hyperfocusist top --limit 20

# Show all tasks in a section
hyperfocusist show DO
hyperfocusist show Queue
hyperfocusist show Review
hyperfocusist show "Review/Ignore"
hyperfocusist show New

# Show status overview
hyperfocusist status
```

### Automatic Updates

#### Daemon Mode (Periodic Sync)

```bash
# Sync every 5 minutes (default)
hyperfocusist daemon

# Sync every 2 minutes
hyperfocusist daemon --interval 120
```

#### Webhook Mode (Real-time Updates)

```bash
# Start webhook server
hyperfocusist webhook --port 8080

# Then expose with ngrok or similar
ngrok http 8080
```

Register your webhook URL at https://developer.todoist.com/appconsole.html

### Todoist Filters

View example filter queries:

```bash
hyperfocusist filters
```

**Example filters to use in Todoist:**

```
# By Section
@hf-section-do              - All DO tasks
@hf-section-queue           - All Queue tasks
@hf-section-review          - All Review tasks
@hf-section-review-ignore   - All Review/Ignore tasks

# By Urgency
@hf-urgency-maximum         - Maximum urgency (due today/past)
@hf-urgency-high            - High urgency (1-7 days)

# By Score
@hf-score-1                 - Highest priority in section
@hf-score-1 | @hf-score-2   - Top 2 priorities

# Combined
@hf-section-do & @hf-score-1    - Top DO tasks
(@hf-section-do | @hf-section-queue) & today
```

### Clear Labels

Remove all Hyperfocus labels from tasks:

```bash
hyperfocusist clear
```

## Python API

```python
from hyperfocusist import TodoistHyperfocusClient

# Initialize client
client = TodoistHyperfocusClient()

# Sync all tasks
result = client.sync_all_tasks()
print(result.summary)

# Get top priority tasks
for task, hf in client.get_top_tasks(limit=5):
    print(f"{task.content}: {hf.section.value} (score: {hf.score})")

# Get tasks in a section
for task, hf in client.get_tasks_by_section("DO"):
    print(f"[{hf.score}] {task.content}")
```

## How Labels Work

Since Todoist doesn't support custom fields, Hyperfocusist uses labels to represent attributes:

- `hf-urgency-maximum`, `hf-urgency-high`, etc.
- `hf-section-do`, `hf-section-queue`, etc.
- `hf-score-1` through `hf-score-8`

These labels are automatically created with appropriate colors and applied to your tasks.

## License

MIT
