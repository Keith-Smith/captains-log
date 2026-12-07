import glob
import os
import re
import json

SAVED_VARS_GLOB = r"D:\Games\Blizzard\World of Warcraft\_retail_\WTF\Account\*\SavedVariables\CaptainsLog.lua"

def find_saved_variables_path():
    files = glob.glob(SAVED_VARS_GLOB)
    for f in files:
        if os.path.exists(f) and os.path.getsize(f) > 0:
            return f
    return None

def clean_lua_value(val_str):
    val_str = val_str.strip()
    if val_str.endswith(","):
        val_str = val_str[:-1].strip()
    if val_str.startswith('"') and val_str.endswith('"'):
        # Strip quotes and decode escape sequences
        s = val_str[1:-1].replace(r'\"', '"')
        return s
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

def parse_captains_log_db(content):
    entries = []
    db_match = re.search(r"CaptainsLogDB\s*=\s*\{(.*)\}\s*$", content, re.DOTALL)
    if not db_match:
        return entries
    
    body = db_match.group(1)
    
    raw_blocks = []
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
        res = {}
        ctx_match = re.search(r'\["context"\]\s*=\s*\{(.*?)\}', block, re.DOTALL)
        if ctx_match:
            ctx_str = ctx_match.group(1)
            context = {}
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

def get_categorized_log_events():
    filepath = find_saved_variables_path()
    if not filepath or not os.path.exists(filepath):
        return {"saved_variables_found": False, "events": None}
    
    try:
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
        raw_entries = parse_captains_log_db(content)
    except Exception as e:
        print("Error reading/parsing SavedVariables:", e)
        return {"saved_variables_found": False, "events": None}
    
    quests_map = {}
    dungeons_map = {}
    npcs_map = {}
    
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

    # Convert to clean lists for frontend dropdowns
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

    return {
        "saved_variables_found": True,
        "file_path": filepath,
        "events": {
            "DUNGEON": dungeon_list,
            "QUEST": quest_list,
            "NPC": npc_list
        }
    }

if __name__ == "__main__":
    res = get_categorized_log_events()
    print("SAVED VARS FOUND:", res["saved_variables_found"])
    if res["saved_variables_found"]:
        print("\n--- DUNGEON LIST ---")
        print(json.dumps(res["events"]["DUNGEON"], indent=2))
        print("\n--- QUEST LIST ---")
        print(json.dumps(res["events"]["QUEST"], indent=2))
        print("\n--- NPC LIST ---")
        print(json.dumps(res["events"]["NPC"], indent=2))
