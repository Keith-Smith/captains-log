from scratch.test_parser import find_saved_variables, parse_lua_table
import json

filepath = find_saved_variables()
with open(filepath, "r", encoding="utf-8") as f:
    content = f.read()

entries = parse_lua_table(content)

# Categorize entries
quests = {}
zones = {}
npcs = {}

for entry in entries:
    event_type = entry.get("event_type", "")
    context = entry.get("context", {})
    zone_name = context.get("zone", "")
    sub_zone = context.get("subZone", "")
    
    # 1. Quests
    if "quest_id" in entry:
        qid = str(entry["quest_id"])
        qtitle = entry.get("quest_title", f"Quest #{qid}")
        if not qtitle.startswith("Unknown Quest"):
            if qid not in quests:
                quests[qid] = {
                    "id": qid,
                    "name": qtitle,
                    "type": "QUEST_COMPLETED",
                    "events": [],
                    "zone": zone_name,
                    "subZone": sub_zone
                }
            quests[qid]["events"].append(f"{event_type} at {zone_name} ({sub_zone})")
            if event_type == "Completed" or (not quests[qid]["name"] or quests[qid]["name"].startswith("Unknown")):
                quests[qid]["name"] = qtitle

    # 2. Dungeons / Zones
    if zone_name:
        if zone_name not in zones:
            zones[zone_name] = {
                "id": zone_name,
                "name": zone_name,
                "type": "DUNGEON_SUMMARY",
                "subzones": set(),
                "events_count": 0
            }
        if sub_zone:
            zones[zone_name]["subzones"].add(sub_zone)
        zones[zone_name]["events_count"] += 1

    # 3. NPC Dialog
    if event_type == "NPC DIALOG":
        text = entry.get("text")
        if text and ":" in text:
            speaker, dialog = text.split(":", 1)
            speaker = speaker.strip()
            dialog = dialog.strip()
            if speaker not in npcs:
                npcs[speaker] = {
                    "id": speaker,
                    "name": speaker,
                    "type": "NPC_DIALOG",
                    "dialogs": [],
                    "zone": zone_name,
                    "subZone": sub_zone
                }
            npcs[speaker]["dialogs"].append(dialog)

print("--- QUESTS ---")
for q in quests.values():
    print(q["name"], f"(ID #{q['id']})", "-", f"Zone: {q['zone']}, {len(q['events'])} events")

print("\n--- ZONES / DUNGEONS ---")
for z in zones.values():
    print(z["name"], f"- Subzones: {list(z['subzones'])}, Events: {z['events_count']}")

print("\n--- NPCS ---")
for n in npcs.values():
    print(n["name"], f"- {len(n['dialogs'])} dialogs: {n['dialogs'][:2]}")
