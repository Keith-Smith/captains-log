# Captain's Log

A real-time **World of Warcraft** Lua addon (`v1.2.0`) and local AI companion that transforms raw gameplay events into lore-grounded, first-person roleplay chronicles.

## Architecture

- **WoW Lua Addon (`CaptainsLog.lua`, `CaptainsLogUI.lua`, `CaptainsLogData.lua`):** Captures quest, zone/dungeon, and NPC dialogue events into `SavedVariables` and renders generated chronicles directly inside the game UI without losing data across `/reload`.
- **Real-Time Log Tailer & Lore RAG (`chat_tailer.py`, `lore_agent.py`, `app.py`):** Monitors `WoWChatLog.txt` for `<CLOG_TRIGGER: ...>` events, scrapes official Wowhead objectives/boss lists/comments, and enforces strict first-person high-fantasy guardrails.
- **Hardware-Aware LLM Router (`ai_router.py`):** Profiles local CUDA VRAM to route inference automatically between a local **Ollama** server (`gemma`) and the **Hugging Face Inference API** (`HF_TOKEN`).
- **Live React + SSE Companion (`frontend/`):** Streams newly drafted journal entries in real time over Server-Sent Events (`Flask` + `React 18` + `Vite 5`).

## Quick Start

```powershell
pip install -r requirements.txt
python app.py
```
