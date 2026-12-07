import glob
import os
import re
import json

SAVED_VARS_PATTERN = r"D:\Games\Blizzard\World of Warcraft\_retail_\WTF\Account\*\SavedVariables\CaptainsLog.lua"

def find_saved_variables():
    matches = glob.glob(SAVED_VARS_PATTERN)
    if matches:
        return matches[0]
    return None

def parse_lua_table(content):
    """
    Parses Lua array of tables from CaptainsLogDB in CaptainsLog.lua.
    CaptainsLogDB = { { ... }, { ... } }
    """
    entries = []
    # Match block between CaptainsLogDB = { and the final }
    db_match = re.search(r"CaptainsLogDB\s*=\s*\{(.*)\}\s*$", content, re.DOTALL)
    if not db_match:
        return entries
    
    body = db_match.group(1)
    
    # Split individual table entries `{ ... }`
    # We can match { ... } blocks by tracking brace levels or regex block matcher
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
        entry = parse_single_lua_block(block)
        if entry:
            entries.append(entry)
            
    return entries

def parse_single_lua_block(block):
    """Parses key-value pairs inside a single Lua block like { ["key"] = val, ... }"""
    res = {}
    
    # Check for context block first
    ctx_match = re.search(r'\["context"\]\s*=\s*\{(.*?)\}', block, re.DOTALL)
    if ctx_match:
        ctx_str = ctx_match.group(1)
        context = {}
        for line in ctx_str.splitlines():
            m = re.search(r'\["(.*?)"\]\s*=\s*(.*?),?$', line.strip())
            if m:
                k, v = m.group(1), m.group(2).strip()
                context[k] = clean_lua_val(v)
        res["context"] = context
        # Remove context subtable from block parsing string
        block = block.replace(ctx_match.group(0), "")
        
    for line in block.splitlines():
        line_s = line.strip()
        if not line_s or line_s == "{" or line_s == "}" or line_s == "}," or line_s == "}":
            continue
        m = re.search(r'\["(.*?)"\]\s*=\s*(.*?),?$', line_s)
        if m:
            k, v = m.group(1), m.group(2).strip()
            res[k] = clean_lua_val(v)
            
    return res

def clean_lua_val(v):
    if v.endswith(","):
        v = v[:-1].strip()
    if v.startswith('"') and v.endswith('"'):
        return v[1:-1].replace(r'\"', '"')
    if v == "true":
        return True
    if v == "false":
        return False
    if v.startswith("nil"):
        return None
    try:
        if "." in v:
            return float(v)
        return int(v)
    except ValueError:
        return v

if __name__ == "__main__":
    filepath = find_saved_variables()
    print("Found file:", filepath)
    if filepath and os.path.exists(filepath):
        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()
        entries = parse_lua_table(content)
        print(f"Parsed {len(entries)} raw log entries.")
        print("Sample entry:", json.dumps(entries[:3], indent=2))
