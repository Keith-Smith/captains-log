"""
app.py

Flask Backend Scaffolding for World of Warcraft AI Companion.
Orchestrates AIRouter, LoreAgent, and WoWLogTailer.
Streams AI-generated journal entries in real-time to the React frontend using Server-Sent Events (SSE).
Includes SavedVariables parser for CaptainsLogDB to extract real character log events.
"""

from __future__ import annotations

import glob
import json
import logging
import os
import queue
import re
import threading
import time
from typing import Any, Dict, List, Optional

from flask import Flask, Response, jsonify, request, redirect, send_from_directory
from flask_cors import CORS

from ai_router import AIRouter
from chat_tailer import WoWLogTailer
from lore_agent import LoreAgent

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("CaptainsLogApp")

app = Flask(__name__)
CORS(app)  # Enable Cross-Origin Resource Sharing for Vite React dev server

# Global In-Memory State
journal_entries: List[Dict[str, Any]] = []
sse_client_queues: List[queue.Queue] = []
queue_lock = threading.Lock()

# Initialize AI Services
logger.info("Initializing AI Router...")
ai_router = AIRouter(engine_type="auto")
lore_agent = LoreAgent(ai_router)

# WoW Log & SavedVariables Paths (Auto-detecting WoW Forever and Retail)
CANDIDATE_LOG_PATHS = [
    r"C:\Games\World of Warcraft\_forever_\Logs\WoWChatLog.txt",
    r"D:\Games\Blizzard\World of Warcraft\_retail_\Logs\WoWChatLog.txt",
]
SAVED_VARS_GLOBS = [
    r"C:\Games\World of Warcraft\_forever_\WTF\Account\*\SavedVariables\CaptainsLog.lua",
    r"D:\Games\Blizzard\World of Warcraft\_retail_\WTF\Account\*\SavedVariables\CaptainsLog.lua",
]

def get_default_log_path() -> str:
    for path in CANDIDATE_LOG_PATHS:
        if os.path.exists(path) or os.path.exists(os.path.dirname(path)):
            return path
    return CANDIDATE_LOG_PATHS[0]

DEFAULT_WOW_LOG_PATH = get_default_log_path()
WOW_LOG_PATH = os.getenv("WOW_LOG_PATH", DEFAULT_WOW_LOG_PATH)
FRONTEND_DIST = os.path.abspath(os.path.join(os.path.dirname(__file__), "frontend", "dist"))


# --- SAVED VARIABLES LUA PARSER ---

def find_saved_variables_path() -> Optional[str]:
    """Finds CaptainsLog.lua SavedVariables file in WoW Account directories."""
    for pattern in SAVED_VARS_GLOBS:
        files = glob.glob(pattern)
        for f in files:
            if os.path.exists(f) and os.path.getsize(f) > 0:
                return f
    # If not yet populated, check for existing account SavedVariables directories
    for base_acc in [
        r"C:\Games\World of Warcraft\_forever_\WTF\Account",
        r"D:\Games\Blizzard\World of Warcraft\_retail_\WTF\Account"
    ]:
        if os.path.exists(base_acc):
            for acc in os.listdir(base_acc):
                sv_dir = os.path.join(base_acc, acc, "SavedVariables")
                if os.path.isdir(sv_dir):
                    return os.path.join(sv_dir, "CaptainsLog.lua")
    return None


def clean_lua_value(val_str: str) -> Any:
    """Sanitizes raw Lua primitive values into Python types."""
    val_str = val_str.strip()
    if val_str.endswith(","):
        val_str = val_str[:-1].strip()
    if val_str.startswith('"') and val_str.endswith('"'):
        return val_str[1:-1].replace(r'\"', '"')
    if val_str == "true":
        return True
    if val_str == "false":
        return False
    if val_str.startswith("nil"):
        return None
    try:
        if "." in val_str:
            return float(val_str)
        return int(val_str)
    except ValueError:
        return val_str


def parse_captains_log_db(content: str) -> List[Dict[str, Any]]:
    """
    Parses CaptainsLogDB table from CaptainsLog.lua SavedVariables file.
    Returns list of parsed event dictionary records.
    """
    entries: List[Dict[str, Any]] = []
    db_match = re.search(r"CaptainsLogDB\s*=\s*\{(.*)\}\s*$", content, re.DOTALL)
    if not db_match:
        return entries

    body = db_match.group(1)

    raw_blocks: List[str] = []
    depth = 0
    start = -1
    for idx, char in enumerate(body):
        if char == '{':
            if depth == 0:
                start = idx
            depth += 1
        elif char == '}':
            depth -= 1
            if depth == 0 and start != -1:
                raw_blocks.append(body[start:idx+1])
                start = -1

    for block in raw_blocks:
        res: Dict[str, Any] = {}
        ctx_match = re.search(r'\["context"\]\s*=\s*\{(.*?)\}', block, re.DOTALL)
        if ctx_match:
            ctx_str = ctx_match.group(1)
            context: Dict[str, Any] = {}
            for line in ctx_str.splitlines():
                m = re.search(r'\["(.*?)"\]\s*=\s*(.*?),?$', line.strip())
                if m:
                    k, v = m.group(1), m.group(2).strip()
                    context[k] = clean_lua_value(v)
            res["context"] = context
            block = block.replace(ctx_match.group(0), "")

        for line in block.splitlines():
            line_s = line.strip()
            if not line_s or line_s in ("{", "}", "},"):
                continue
            m = re.search(r'\["(.*?)"\]\s*=\s*(.*?),?$', line_s)
            if m:
                k, v = m.group(1), m.group(2).strip()
                res[k] = clean_lua_value(v)
        if res:
            entries.append(res)

    return entries


def get_categorized_log_events() -> Dict[str, Any]:
    """
    Extracts, categorizes, and formats Keisu's real logged events from SavedVariables.
    Returns clean lists for DUNGEON, QUEST, and NPC categories.
    """
    filepath = find_saved_variables_path()
    if not filepath or not os.path.exists(filepath):
        return {"saved_variables_found": False, "events": None}

    try:
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
        raw_entries = parse_captains_log_db(content)
    except Exception as e:
        logger.error("Error reading SavedVariables CaptainsLog.lua: %s", e)
        return {"saved_variables_found": False, "events": None}

    quests_map: Dict[str, Dict[str, Any]] = {}
    dungeons_map: Dict[str, Dict[str, Any]] = {}
    npcs_map: Dict[str, Dict[str, Any]] = {}

    for entry in raw_entries:
        event_type = entry.get("event_type", "")
        context = entry.get("context", {})
        zone = context.get("zone", "")
        sub_zone = context.get("subZone", "")

        # Quests
        if "quest_id" in entry:
            qid = str(entry["quest_id"])
            qtitle = entry.get("quest_title", f"Quest #{qid}")
            if qid not in quests_map:
                quests_map[qid] = {
                    "id": qid,
                    "name": qtitle,
                    "type": "QUEST_COMPLETED",
                    "zone": zone,
                    "subZone": sub_zone,
                    "statuses": set()
                }
            if not qtitle.startswith("Unknown Quest"):
                quests_map[qid]["name"] = qtitle
            quests_map[qid]["statuses"].add(event_type)

        # Dungeons / Zones
        if zone:
            if zone not in dungeons_map:
                dungeons_map[zone] = {
                    "id": zone,
                    "name": zone,
                    "type": "DUNGEON_SUMMARY",
                    "subzones": set(),
                    "events_count": 0
                }
            if sub_zone:
                dungeons_map[zone]["subzones"].add(sub_zone)
            dungeons_map[zone]["events_count"] += 1

        # NPC Dialogs
        if event_type == "NPC DIALOG":
            text = entry.get("text")
            if text and isinstance(text, str) and ":" in text:
                speaker, dialog = text.split(":", 1)
                speaker = speaker.strip()
                dialog = dialog.strip()
                if speaker not in npcs_map:
                    npcs_map[speaker] = {
                        "id": speaker,
                        "name": speaker,
                        "type": "NPC_DIALOG",
                        "dialogs": [],
                        "zone": zone,
                        "subZone": sub_zone
                    }
                npcs_map[speaker]["dialogs"].append(dialog)

    # Clean formatted lists for frontend dropdowns
    quest_list = []
    for qid, qdata in quests_map.items():
        if qdata["name"].startswith("Unknown Quest"):
            continue
        statuses = ", ".join(sorted(list(qdata["statuses"])))
        loc = f"{qdata['zone']}" + (f" ({qdata['subZone']})" if qdata['subZone'] else "")
        quest_list.append({
            "name": qdata["name"],
            "type": "QUEST_COMPLETED",
            "id": qid,
            "log": f"Logged quest {qdata['name']} (ID #{qid}) [{statuses}] in {loc}"
        })

    dungeon_list = []
    for zname, zdata in dungeons_map.items():
        subz_str = ", ".join(sorted(list(zdata["subzones"]))) if zdata["subzones"] else zname
        dungeon_list.append({
            "name": zname,
            "type": "DUNGEON_SUMMARY",
            "id": zname,
            "log": f"Explored {zname} with subzones: {subz_str} ({zdata['events_count']} logged events)"
        })

    npc_list = []
    for npc_name, npc_data in npcs_map.items():
        sample_dialog = npc_data["dialogs"][0] if npc_data["dialogs"] else "Encountered in-game"
        npc_list.append({
            "name": npc_name,
            "type": "NPC_DIALOG",
            "id": npc_name,
            "log": f"{npc_name}: \"{sample_dialog}\""
        })

    # Chapter Aggregation (Group Quests into Zone Chapters)
    chapters_map: Dict[str, List[Dict[str, Any]]] = {}
    for qid, qdata in quests_map.items():
        if qdata["name"].startswith("Unknown Quest"):
            continue
        zname = qdata["zone"] or "General World"
        if zname not in chapters_map:
            chapters_map[zname] = []
        chapters_map[zname].append(qdata)

    chapter_list = []
    for zname, qdata_list in chapters_map.items():
        q_names = [q["name"] for q in qdata_list]
        names_str = ", ".join(q_names)
        first_qid = qdata_list[0]["id"]
        chapter_list.append({
            "name": f"{zname} Chapter ({len(qdata_list)} Quests: {names_str})",
            "type": "CHAPTER_SUMMARY",
            "id": first_qid,
            "log": f"Zone Quest Chapter in {zname} encompassing: {names_str}"
        })

    return {
        "saved_variables_found": True,
        "file_path": filepath,
        "events": {
            "CHAPTER": chapter_list,
            "DUNGEON": dungeon_list,
            "QUEST": quest_list,
            "NPC": npc_list
        }
    }


def broadcast_sse_event(entry: Dict[str, Any]) -> None:
    """Pushes a newly generated journal entry to all connected SSE client queues."""
    event_data = f"data: {json.dumps(entry)}\n\n"
    with queue_lock:
        for q in sse_client_queues:
            q.put(event_data)


def handle_wow_trigger(trigger_string: str) -> None:
    """
    Callback function invoked by WoWLogTailer when a <CLOG_TRIGGER: ...> event is detected.
    Parses the trigger, scrapes Wowhead context via LoreAgent, generates an entry,
    stores it in-memory, and broadcasts it to connected SSE clients.
    """
    logger.info("Received WoW Log Trigger: '%s'", trigger_string)

    parts = trigger_string.split(":", 1)
    trigger_type = parts[0].strip()
    entity_id = parts[1].strip() if len(parts) > 1 else "default"

    raw_logs = f"[Real-Time Trigger Event: {trigger_string}]"

    try:
        narrative_text = lore_agent.draft_journal_entry(
            trigger_type=trigger_type,
            entity_id=entity_id,
            raw_logs=raw_logs,
        )
    except Exception as err:
        logger.error("Error drafting journal entry: %s", err)
        narrative_text = f"An error occurred while chronicling this event: {err}"

    entry_id = len(journal_entries) + 1
    new_entry = {
        "id": entry_id,
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "trigger": trigger_string,
        "type": trigger_type,
        "content": narrative_text,
    }

    journal_entries.append(new_entry)
    logger.info("Generated Journal Entry #%d for trigger '%s'", entry_id, trigger_string)

    broadcast_sse_event(new_entry)


# Initialize and start background WoWLogTailer
log_tailer = WoWLogTailer(log_path=WOW_LOG_PATH, callback_function=handle_wow_trigger)
log_tailer.start()


@app.route("/api/status", methods=["GET"])
def get_status():
    """Returns system hardware status and active AI engine details."""
    profile = ai_router.profile
    engine_name = type(ai_router.engine).__name__
    model_name = getattr(ai_router.engine, "model_name", "N/A")

    return jsonify({
        "status": "online",
        "active_engine": engine_name,
        "model_name": model_name,
        "recommended_engine": profile.get("recommended_engine", "unknown"),
        "has_gpu": profile.get("has_gpu", False),
        "vram_gb": profile.get("vram_gb", 0.0),
        "entry_count": len(journal_entries),
    })


@app.route("/api/log_events", methods=["GET"])
def get_log_events():
    """Returns Keisu's real logged events parsed from CaptainsLog SavedVariables, categorized cleanly."""
    return jsonify(get_categorized_log_events())


@app.route("/api/entries", methods=["GET"])
def get_entries():
    """Returns all in-memory journal entries."""
    return jsonify(journal_entries)


from slpp import slpp as lua


def write_story_to_addon_data(entry_data: dict) -> None:
    """
    Appends newly generated AI narrative directly into CaptainsLogData.lua in the addon directory.
    World of Warcraft NEVER overwrites addon source files on /reload, guaranteeing 100% reliable story populating!
    """
    addon_paths = [
        r"C:\Games\World of Warcraft\_forever_\Interface\AddOns\CaptainsLog\CaptainsLogData.lua",
        r"D:\Games\Blizzard\World of Warcraft\_retail_\Interface\AddOns\CaptainsLog\CaptainsLogData.lua",
        os.path.abspath(os.path.join(os.path.dirname(__file__), "CaptainsLogData.lua"))
    ]

    title_val = entry_data.get("title") or entry_data.get("trigger") or "Unknown Event"
    narrative_val = entry_data.get("content") or entry_data.get("narrative") or ""
    cat_val = entry_data.get("type") or entry_data.get("trigger") or "CHRONICLE"
    time_val = entry_data.get("timestamp") or time.strftime("%Y-%m-%d %H:%M:%S")

    entry_id = int(time.time())
    title_clean = title_val.replace('"', '\\"')
    narrative_clean = narrative_val.replace("]]", "] ]")
    if narrative_clean.startswith("## "):
        narrative_clean = narrative_clean[3:].lstrip()
    elif narrative_clean.startswith("# "):
        narrative_clean = narrative_clean[2:].lstrip()

    lua_block = f"""
CaptainsLogData = CaptainsLogData or {{}}
CaptainsLogData.summaries = CaptainsLogData.summaries or {{}}
table.insert(CaptainsLogData.summaries, {{
    id = {entry_id},
    title = "{title_clean}",
    timestamp = "{time_val}",
    category = "{cat_val}",
    narrative = [[{narrative_clean}]]
}})
"""

    for path in addon_paths:
        try:
            with open(path, "a", encoding="utf-8") as f:
                f.write(lua_block)
            logger.info("[write_story_to_addon_data] Appended AI story '%s' to '%s'", title_val, path)
        except Exception as err:
            logger.error("[write_story_to_addon_data] Failed writing to '%s': %s", path, err)


def write_story_to_saved_variables(entry_data: dict) -> None:
    """
    Reads the existing WoW SavedVariables file using SLPP parser, 
    appends the new AI story to CaptainsLogDB.summaries, 
    and writes it back in valid Lua table syntax. Also writes to addon data bridge.
    """
    # 1. Write to Addon Live Bridge file (bypasses WoW SavedVariables /reload disk overwrite!)
    write_story_to_addon_data(entry_data)

    filepath = find_saved_variables_path()
    if not filepath or not os.path.exists(filepath):
        logger.warning("[write_story_to_saved_variables] SavedVariables file not found.")
        return

    db_name = "CaptainsLogDB"

    # 2. Read existing Lua data
    python_db = {}
    try:
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            lua_content = f.read().strip()
            if lua_content.startswith(f"{db_name} ="):
                lua_content = lua_content[len(f"{db_name} ="):].strip()
            python_db = lua.decode(lua_content) or {}
    except Exception as e:
        logger.error("Failed to parse SavedVariables with SLPP: %s", e)
        python_db = {}

    if not isinstance(python_db, dict):
        python_db = {"events": python_db if isinstance(python_db, list) else []}

    # 3. Ensure the "summaries" table exists
    if "summaries" not in python_db or not isinstance(python_db["summaries"], (list, dict)):
        python_db["summaries"] = []

    # 4. Format new entry for Lua
    title_val = entry_data.get("title") or entry_data.get("trigger") or "Unknown Event"
    narrative_val = entry_data.get("content") or entry_data.get("narrative") or ""
    cat_val = entry_data.get("type") or entry_data.get("trigger") or "CHRONICLE"
    time_val = entry_data.get("timestamp") or time.strftime("%Y-%m-%d %H:%M:%S")

    lua_entry = {
        "id": int(time.time()),
        "title": title_val,
        "timestamp": time_val,
        "category": cat_val,
        "narrative": narrative_val,
    }

    # 5. Append entry
    if isinstance(python_db["summaries"], list):
        python_db["summaries"].append(lua_entry)
    elif isinstance(python_db["summaries"], dict):
        next_key = len(python_db["summaries"]) + 1
        python_db["summaries"][next_key] = lua_entry

    # 6. Encode back to Lua string via SLPP and save
    try:
        new_lua_string = lua.encode(python_db)
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(f"{db_name} = {new_lua_string}\n")
        logger.info("[app.py] Successfully wrote AI story '%s' to SavedVariables via SLPP!", title_val)
    except Exception as e:
        logger.error("[app.py] Failed to write SavedVariables via SLPP: %s", e)


def append_summary_to_saved_variables(title: str, category: str, narrative: str) -> None:
    """Wrapper function maintaining backwards compatibility."""
    write_story_to_saved_variables({
        "title": title,
        "type": category,
        "content": narrative,
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
    })


def _process_simulation(trigger_type: str, entity_id: str, raw_logs: str) -> None:
    """Async worker function for generating simulated stories in background thread."""
    try:
        story = lore_agent.draft_journal_entry(trigger_type, entity_id, raw_logs)
    except Exception as e:
        story = f"Failed to draft story: {str(e)}"

    entry_id = len(journal_entries) + 1

    # Resolve clean human title for SavedVariables
    title = entity_id
    if raw_logs and ("Chapter" in raw_logs or "Encompassing" in raw_logs or "chain" in raw_logs.lower()):
        title = raw_logs.replace("Completed ", "").replace("Zone Quest ", "").strip()
        if ":" in title:
            title = title.split(":")[0].strip()
    elif raw_logs and ":" in raw_logs and not raw_logs.startswith("["):
        title = raw_logs.split(":")[0].strip()
    elif not entity_id.isdigit():
        title = entity_id

    entry_data = {
        "id": entry_id,
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "trigger": trigger_type,
        "type": trigger_type,
        "title": title,
        "entity_id": entity_id,
        "content": story,
    }

    journal_entries.append(entry_data)
    write_story_to_saved_variables(entry_data)
    logger.info("Generated Simulated Entry #%d for '%s' (%s)", entry_id, trigger_type, title)
    broadcast_sse_event(entry_data)


@app.route("/api/simulate", methods=["POST"])
def simulate_trigger():
    """
    Simulation endpoint invoked by React frontend test buttons.
    Launches AI generation in a background thread and returns instant 200 OK.
    The generated story is broadcast to connected SSE clients upon completion.
    """
    data = request.get_json() or {}
    trigger_type = data.get("trigger_type", "QUEST_COMPLETED")
    entity_id = data.get("entity_id", "96053")
    raw_logs = data.get("raw_logs", "Simulated in-game event.")

    threading.Thread(
        target=_process_simulation,
        args=(trigger_type, entity_id, raw_logs),
        daemon=True,
    ).start()

    return jsonify({"status": "queued", "message": "Simulation queued for generation."})


@app.route("/api/trigger", methods=["POST"])
def manual_trigger():
    """Manual API endpoint to simulate a WoW trigger event for testing."""
    data = request.json or {}
    trigger_str = data.get("trigger", "DUNGEON_SUMMARY")

    threading.Thread(target=handle_wow_trigger, args=(trigger_str,), daemon=True).start()
    return jsonify({"message": f"Trigger '{trigger_str}' queued for generation."})


@app.route("/api/stream", methods=["GET"])
def sse_stream():
    """Server-Sent Events (SSE) streaming endpoint."""
    def event_generator(client_queue: queue.Queue):
        try:
            yield f"data: {json.dumps({'type': 'connection', 'message': 'SSE Connected'})}\n\n"
            while True:
                data = client_queue.get()
                yield data
        except GeneratorExit:
            logger.info("SSE Client disconnected.")
            with queue_lock:
                if client_queue in sse_client_queues:
                    sse_client_queues.remove(client_queue)

    client_queue = queue.Queue()
    with queue_lock:
        sse_client_queues.append(client_queue)

    logger.info("New SSE Client connected.")
    return Response(event_generator(client_queue), mimetype="text/event-stream")


@app.route("/", methods=["GET"])
def serve_root():
    """Serves built static frontend files if frontend/dist exists, otherwise redirects to Vite React dev server."""
    if os.path.exists(FRONTEND_DIST) and os.path.isdir(FRONTEND_DIST):
        return send_from_directory(FRONTEND_DIST, "index.html")
    return redirect("http://localhost:5173/")


@app.route("/<path:path>", methods=["GET", "POST"])
def serve_static(path: str):
    """Serves static assets from frontend/dist if available, otherwise redirects to Vite dev server."""
    if path.startswith("api/"):
        return jsonify({"error": "API route not found"}), 404

    if request.method != "GET":
        return jsonify({"error": "Method Not Allowed"}), 405

    if os.path.exists(FRONTEND_DIST) and os.path.isdir(FRONTEND_DIST):
        target_path = os.path.join(FRONTEND_DIST, path)
        if os.path.exists(target_path):
            return send_from_directory(FRONTEND_DIST, path)
        return send_from_directory(FRONTEND_DIST, "index.html")
    return redirect(f"http://localhost:5173/{path}")


if __name__ == "__main__":
    logger.info("Starting Captain's Log Flask Backend Server on http://localhost:5000...")
    app.run(host="0.0.0.0", port=5000, debug=False, threaded=True)
