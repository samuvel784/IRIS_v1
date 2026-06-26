# IRIS
### Interactive Reliable Intelligent Sidekick

A real-time voice AI assistant that can hear, see, understand, and control
your computer. Supports Windows, macOS, and Linux. Local execution with no
subscriptions.

---

## One-Click Setup (Windows)

**1. Install everything automatically**

Double-click `install.bat` — it creates a virtual environment, installs all
dependencies, and generates an API key template.

**2. Add your API keys**

Open `config\api_keys.json` and paste your keys:

```json
{
    "gemini_api_key": "your-gemini-key-here",
    "openrouter_api_key": "your-openrouter-key-here"
}
```

| Key | Where to get it |
|---|---|
| Gemini API | https://aistudio.google.com/apikey (free) |
| OpenRouter API | https://openrouter.ai/keys (free) |

**3. Launch IRIS**

Double-click `start.bat`. That's it — speak or type your commands.

---

## Quick Start (macOS / Linux)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
cp config/api_keys.json.example config/api_keys.json
# Edit config/api_keys.json with your API keys
python main.py
```

---

## Capabilities

| Feature | Description |
|---|---|
| **Real-time Voice** | Ultra-low latency conversation in any language |
| **System Control** | Launch apps, manage files, execute commands |
| **Browser Automation** | Navigate, search, click, fill forms via Playwright |
| **Screen Vision** | Real-time screen and webcam analysis |
| **Intent Engine** | Multilingual NL routing via regex + dict + LLM hybrid pipeline |
| **Autonomous Tasks** | Multi-step planning, execution, and dynamic replanning |
| **Tool Auto-Discovery** | Automatically registers 29+ tools from actions, plugins, and drivers |
| **Capability Scoring** | Tracks success rates, preferred tools by intent, and verification |
| **Workspace Profiles** | Save and restore app layouts (coding, focus profiles) |
| **NL Automation** | Convert natural language into executable DAGs |
| **Proactive Suggestions** | Learning suggestion engine with acceptance-rate confidence |
| **System Health** | CPU, RAM, queue, latency monitoring with load-aware routing |
| **Event Bus** | 15+ standardized events for all subsystems (pub-sub) |
| **Feature Flags** | Versioned feature toggles for subsystems |
| **Persistent Memory** | Activity timeline, session logs, consolidated memory |
| **Messaging** | Send WhatsApp, Telegram, Instagram, Discord DMs via voice |
| **Email** | Send and read emails (SMTP + IMAP) |
| **Phone Control** | Connect Android phone via ADB for SMS, calls, apps |
| **File Operations** | Create, edit, organize files and folders |
| **Game Management** | Install and update Steam / Epic games |
| **Hybrid Input** | Switch between voice, keyboard, and text seamlessly |

---

## Architecture

IRIS uses an event-driven, intent-routed architecture with a self-verifying execution loop:

```
User Voice/Text
      │
      ▼
  IntentEngine ──fast_command──► Command Registry
      │        ──direct_tool───► Tool Discovery → Handler
      │        ──planner───────► Planner → Executor
      ▼
  Event Bus  ◄── tool.started / tool.completed / tool.failed ──
      │
      ├──► System Health (load-aware routing)
      ├──► Suggestion Engine (proactive rules)
      ├──► Capability Registry (preferred tools by success rate)
      ├──► Confidence Tracker (verification + duration)
      ├──► Context Service (WorldState snapshots)
      └──► Long Term Memory (activity timeline)
```

### Key Components

| Component | Role |
|---|---|
| **Event Bus** (`services/event_bus.py`) | 15+ typed events — backbone of all subsystem communication |
| **IntentEngine** (`services/model_router.py`) | 3-tier routing: fast command → direct tool → LLM planner |
| **Tool Discovery** (`core/tool_discovery.py`) | Auto-registers 29+ tools from `actions/`, `tools/`, `plugins/`, `drivers/`, `skills/` |
| **Capability Registry** (`core/capability_registry.py`) | Scores tools by success rate, recommends preferred tool per intent |
| **Executor** (`agent/executor.py`) | Handler dispatch, verification, confirmation gates, latency tracking |
| **Task Queue** (`agent/task_queue.py`) | Priority-ordered, dependency-aware, pause/resume, duration tracking |
| **System Health** (`services/system_health.py`) | CPU/RAM/queue/latency → load level → IntentEngine skips LLM when loaded |
| **Feature Flags** (`config/features.json`) | Versioned toggles for all subsystems (intent_engine, suggestions, automation, etc.) |
| **Capability Schema** (`core/capability_schema.py`) | Standardized metadata dict consumed by discovery, registry, planner, dashboard |

### Data Flow

1. User speaks or types → **IntentEngine.resolve()** classifies intent
2. If confidence ≥ 0.95 + COMMAND → **fast_command** (instant regex match)
3. If confidence ≥ 0.85 + complexity < 0.4 → **direct_tool** (via Tool Discovery)
4. Otherwise → **planner** builds a multi-step plan using highest-scored tools
5. **Executor** runs each step: publishes events, verifies results, records latency
6. All events flow through the **Event Bus** → system health, suggestions, timeline, dashboard

---

## Requirements

| Requirement | Details |
|---|---|
| **OS** | Windows 10/11, macOS 13+, or Linux (x64) |
| **Python** | 3.11 or 3.12 |
| **RAM** | 8 GB minimum, 16 GB recommended |
| **Microphone** | Required for voice interaction |
| **Internet** | Required for AI model access |
| **API Keys** | Free Gemini API key + OpenRouter API key |

---

## Project Structure

```
IRIS/
├── actions/         # Tool implementations (messaging, browser, email, etc.)
│   └── workspace.py # Workspace profile management
├── agent/           # Planning, execution, error handling, task queue
├── config/          # API keys, tool definitions, feature flags, workspace profiles
│   ├── tool_definitions.py  # 34 TOOL_DECLARATIONS — source of truth
│   ├── features.json        # Versioned feature flags
│   └── workspaces/          # Coding, focus workspace profiles
├── core/            # System prompt, tool discovery, capability scoring, schema
│   ├── tool_discovery.py    # Auto-discovers 29+ tools from actions/
│   ├── capability_registry.py # Scoring and preferred tool selection
│   ├── capability_schema.py # Standardized CAPABILITY metadata
│   ├── verifier.py          # Per-tool verification dispatch
│   └── driver_interface.py  # ABC for future driver system
├── memory/          # Long-term memory and activity timeline
├── mobile/          # Android companion web app
├── plugins/         # Plugin system
├── scripts/         # Development utilities
├── services/        # Core event bus, intent engine, health, suggestions
│   ├── event_bus.py         # 15+ standardized events (pub-sub)
│   ├── model_router.py      # IntentEngine — hybrid regex/dict/LLM routing
│   ├── system_health.py     # CPU/RAM/queue/latency monitoring
│   ├── confidence_tracker.py # Tool success rate and duration tracking
│   ├── suggestion_engine.py # Learning proactive suggestions
│   ├── nl_automation.py     # NL → DAG automation parser
│   ├── automation_rules.py  # DAG execution engine
│   ├── context_service.py   # WorldState immutable context
│   ├── feature_flags.py     # Runtime feature toggle service
│   └── command_registry.py  # 10 fast regex command handlers
├── tools/           # Low-level tool modules (web, device)
├── data/            # Runtime data (activity timeline, session logs, stats)
├── main.py          # Entry point
├── ui.py            # PyQt6 desktop UI (ArcReactor orb, dashboard)
├── install.bat      # One-click installer (Windows)
├── start.bat        # One-click launcher (Windows)
├── setup.py         # Python setup script
└── PHONE_SETUP.md   # Phone connection guide
```

---

## Additional Scripts

| Script | Purpose |
|---|---|
| `install.bat` | Install all dependencies and create config template |
| `start.bat` | Launch IRIS |
| `cleanup_deps.bat` | Remove virtual environment and all installed packages |
| `clear_user_data.bat` | Clear data/, memory/, logs/, and backup API keys |
| `setup.py` | Python-based install (cross-platform) |
| `PHONE_SETUP.md` | Guide for connecting Android phone via ADB / dashboard |

---

## License

Personal and non-commercial use only.
Licensed under Creative Commons BY-NC 4.0.
