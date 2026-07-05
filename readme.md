# Plexus

Plexus is a personal knowledge graph. You save things you read — tweets, Substack posts, PDFs — and they become structured, searchable memory that your AI can use later.

---

## What Plexus Does

| Capability | What it means for the user |
|---|---|
| **Remember** | Save content into your private knowledge graph |
| **Recall** | Search memory with natural language |
| **Explore** | See connections in a mind map on the dashboard |
| **Connect AI** | Let agents read and write your memory while you work |

Each user gets an isolated memory space. Nothing is shared across accounts.

---

## The Four Pillars

### 1. iOS Shortcut — primary data ingestion

The Shortcut is the main way content enters Plexus.

From any app on iPhone, users share:
- **Tweets** from X
- **Substack blogs** from Safari
- **PDFs** from Files or other apps
- **Any URL** or text

The Shortcut sends content to Plexus with the user's API key. No copy-paste, no manual upload — share sheet → memory.

This is intentional: Plexus is built around mobile capture. The web app is for viewing, searching, and managing — not for day-to-day saving.

---

### 2. Decodo — turning links into readable memory

When a user saves a **URL** (tweet, Substack post, article), Plexus doesn't store the link alone. It needs the actual content.

**Decodo** is the scraping layer:
- Fetches the page behind the URL
- Handles dynamic sites and anti-bot pages
- Returns clean HTML for processing

Plexus then applies **source-specific extraction**:
- **Twitter/X** → author + tweet text
- **Substack** → author, post title, body
- **Other URLs** → full scraped content

Only after extraction does content go to Cognee. A tweet becomes structured text, not a dead link.

URL-based saves are **queued and processed in the background**, so the Shortcut gets a fast response while scraping runs async.

---

### 3. Cognee — the knowledge graph engine

**Cognee** is Plexus's long-term memory backend. Every user gets a **private dataset** provisioned at signup.

What Cognee does:
- **Ingests** text and files into the graph
- **Extracts** entities and relationships (people, topics, ideas)
- **Indexes** content for semantic search
- **Powers** the dashboard mind map

| User action | What Cognee stores |
|---|---|
| Share a tweet | Tweet text + metadata, tagged by source app |
| Share a Substack post | Author, title, body |
| Share a PDF | File content, extracted and graphed |
| Recall a query | Ranked memories with source links |

Cognee is the "brain" — Plexus is the product layer that makes it easy to fill and use that brain from a phone and from AI tools.

---

### 4. MCP & Poke — two ways to connect AI

After onboarding, users choose how their AI accesses Plexus:

#### Option A: Own MCP client (power users)

**MCP (Model Context Protocol)** is a standard for AI tools to call external capabilities.

Plexus exposes an MCP server with tools like:
- **remember** — save text or URLs
- **recall** — search memory
- **forget** — remove a memory
- **improve** — enrich the graph after new data
- **memory_status** — check connection health

Works with **Cursor**, **Claude Desktop**, and other MCP-capable clients. User gets a personal MCP URL + API key during onboarding.

#### Option B: Plexus via Poke (no setup)

**Poke** is a consumer AI agent platform. Users who don't have MCP can use a pre-built **Plexus recipe** in Poke:
1. Generate a Plexus API key in onboarding
2. Open the [Plexus Poke recipe](https://poke.com/r/Y_kr7B5F7gD)
3. Paste the API key when prompted

Poke talks to Plexus on the user's behalf — same remember/recall capabilities, no MCP configuration.

---

## User Journey (Product View)

```mermaid
flowchart LR
    A[Sign up] --> B[Onboarding]
    B --> C[Install iOS Shortcut]
    C --> D[Add API key to Shortcut]
    D --> E[Connect AI<br/>MCP or Poke]
    E --> F[Dashboard]

    F --> G[Share content from phone]
    G --> H[See mind map grow]
    F --> I[Recall in web or via AI]
```

### Onboarding (3 steps)
1. **Get the Shortcut** — install from iCloud
2. **Add API key** — share a fresh key into Shortcuts
3. **Connect AI** — MCP URL for own agent, or Poke recipe + API key

### Daily use
1. Read something on phone → Share to Plexus Shortcut
2. Plexus scrapes (if URL) → Cognee builds graph
3. Dashboard shows new nodes and processing status
4. Ask AI (via MCP or Poke) or use Recall in the web app

---

## Plexus Web App — surfaces

| Surface | Purpose |
|---|---|
| **Dashboard** | Mind map + processing jobs + post-onboarding ingestion guide |
| **Remember** | Manually add content from desktop |
| **Recall** | Search your memory in the browser |
| **Settings** | API keys, dataset status, theme, logout |

Auth is email/password today. Google sign-in is planned (coming soon).

---

## Content Types & Processing

| Content | How it enters | What happens |
|---|---|---|
| **Tweet** | Share from X via Shortcut | Decodo scrapes → extract author + text → Cognee |
| **Substack** | Share from Safari via Shortcut | Decodo scrapes → extract post body → Cognee |
| **PDF** | Share from Files via Shortcut | File upload → Cognee extracts text |
| **Plain text** | Shortcut or web Remember | Direct to Cognee |
| **Other URL** | Shortcut or MCP | Decodo scrape → Cognee |

---

## Trust & Isolation

- **Per-user dataset** in Cognee — memories never mix between accounts
- **API keys** gate Shortcut, Poke, and MCP access
- **Supabase** handles auth and user profiles
- Logout clears local app state (onboarding, preferences)

---

## System Roles (Summary)

| Component | Role in the product |
|---|---|
| **iOS Shortcut** | Primary capture — share anything into Plexus |
| **Decodo** | Fetch and unlock URL content (tweets, blogs, articles) |
| **Cognee** | Store, graph, and search personal knowledge |
| **MCP** | Standard AI integration for Cursor, Claude, etc. |
| **Poke** | Easy AI access without MCP setup |
| **Plexus Web** | View graph, search, manage keys, onboard |

---

## One-Line Summary

**Plexus turns what you read on your phone into a personal knowledge graph — scraped by Decodo, stored in Cognee, and accessible from your AI via MCP or Poke.**
