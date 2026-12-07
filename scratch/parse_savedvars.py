import glob
import os
import re
import json

def parse_captains_log_db():
    pattern = r"D:\Games\Blizzard\World of Warcraft\_retail_\WTF\Account\*\SavedVariables\CaptainsLog.lua"
    matches = glob.glob(pattern)
    if not matches:
        print("No SavedVariables found.")
        return []

    saved_vars_path = matches[0]
    print(f"Parsing SavedVariables from: {saved_vars_path}")

    with open(saved_vars_path, "r", encoding="utf-8", errors="ignore") as f:
        content = f.read()

    # Extract all entry blocks
    # Each entry in CaptainsLogDB is a table inside CaptainsLogDB = { ... }
    # Let's match each table entry: { ["quest_id"] = ..., ... }
    blocks = re.findall(r'\{\s*\["(.*?)\}\s*,', content, re.DOTALL)
    print(f"Raw blocks found: {len(blocks)}")

    parsed_entries = []
    # Let's parse tables using regex for key-values
    # Or split on table boundaries:
    raw_tables = content.split("{\n")
    for t in raw_tables[1:]:
        t_clean = t.split("},\n")[0]
        entry = {}

        # Extract quest_id
        qid = re.search(r'\["quest_id"\]\s*=\s*(\d+)', t_clean)
        if qid: entry["quest_id"] = qid.group(1)

        # Extract event_type
        ev = re.search(r'\["event_type"\]\s*=\s*"([^"]+)"', t_clean)
        if ev: entry["event_type"] = ev.group(1)

        # Extract quest_title
        title = re.search(r'\["quest_title"\]\s*=\s*"([^"]+)"', t_clean)
        if title: entry["quest_title"] = title.group(1)

        # Extract text (journal or chat)
        text = re.search(r'\["text"\]\s*=\s*"([^"]+)"', t_clean)
        if text: entry["text"] = text.group(1)

        # Extract zone
        zone = re.search(r'\["zone"\]\s*=\s*"([^"]+)"', t_clean)
        if zone: entry["zone"] = zone.group(1)

        # Extract subZone
        subZone = re.search(r'\["subZone"\]\s*=\s*"([^"]+)"', t_clean)
        if subZone: entry["subZone"] = subZone.group(1)

        # Extract timestamp
        ts = re.search(r'\["timestamp"\]\s*=\s*"([^"]+)"', t_clean)
        if ts: entry["timestamp"] = ts.group(1)

        if entry.get("event_type"):
            parsed_entries.append(entry)

    print(f"Successfully parsed {len(parsed_entries)} entries from Keisu's actual gameplay!")
    for e in parsed_entries[:10]:
        print(" ", e)

    return parsed_entries

if __name__ == "__main__":
    parse_captains_log_db()
