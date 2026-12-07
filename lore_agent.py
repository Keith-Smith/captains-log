"""
lore_agent.py

Lore Scraper & AI Journal Drafter for Captain's Log.
Fetches contextual lore metadata, official summaries, real zone/location info, quest objectives,
boss/mob lists, and Wowhead Top User Comments (Quests, NPCs, Cutscenes/Movies, Zones)
and utilizes the AIRouter Strategy Engine to weave raw gameplay logs into grounded,
100% lore-accurate RP journal entries for Keisu following a rich multi-act narrative structure.

Includes strict Guardrails:
- First-Person Perspective Only: Keisu IS the author ('I', 'my', 'we'). NEVER write in 3rd person ('Keisu stood...').
- Zero Fourth-Wall Breaking: Keisu lives inside Azeroth. Strictly ban developer meta ('whoever designed this place'), gaming terms ('zones', 'guilds', 'levels'), and cross-franchise hallucinations ('Scosglen', 'Diablo').
- Grim, Epic High-Fantasy Tone: Warcraft universe (Chris Metzen style), banning modern frat/casual slang.
- Fact-Locking: Forbids inventing unlisted bosses or fake artifacts.
"""

from __future__ import annotations

import logging
import re
from datetime import datetime
from typing import Any, Dict, List
import requests
from bs4 import BeautifulSoup
from ai_router import AIRouter

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("LoreAgent")

# Mapping for zone IDs if specific requested ID maps to known Wowhead zone
ZONE_ID_MAP = {
    "3714": "3713",  # Blood Furnace ID mapping
    "Magisters' Terrace": "4131",
    "Magisters Terrace": "4131",
}


class LoreAgent:
    """
    Scrapes Wowhead metadata, location info, quest objectives, boss lists, and top player comments
    for Azerothian entities (quests, NPCs, cutscenes, zones) and generates grounded, non-hallucinated
    roleplay journal entries via AIRouter using a multi-act epic high-fantasy structure.
    """

    def __init__(self, ai_router: AIRouter) -> None:
        self.ai_router = ai_router
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:128.0) "
                "Gecko/20100101 Firefox/128.0"
            ),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
            "Upgrade-Insecure-Requests": "1"
        })

    def _parse_dungeon_logs(self, raw_logs: str) -> Dict[str, Any]:
        """
        Extracts structured data (party members, bosses encountered, chronological timeline)
        from raw in-game logs using regex pattern matching.
        """
        party_members: set[str] = set()
        bosses_encountered: set[str] = set()
        timeline_items: List[str] = []

        lines = [line.strip() for line in raw_logs.splitlines() if line.strip()]

        # Regex patterns for party chat and NPC dialogue/yells
        party_pattern = re.compile(
            r'\[(?:Party|PARTY CHAT|Instance)\]\s*(?:\[([^\]:]+)\]|([A-Za-z0-9à-ÿ\'\s]+))\s*:',
            re.IGNORECASE
        )
        npc_pattern = re.compile(
            r'\[(?:NPC[ _]DIALOG|Monster Yell|Yell|Say)\]\s*(?:\[([^\]:]+)\]|([A-Za-z0-9à-ÿ\'\s]+))\s*:',
            re.IGNORECASE
        )

        for line in lines:
            timeline_items.append(f"- {line}")

            # Extract party members
            party_match = party_pattern.search(line)
            if party_match:
                name = (party_match.group(1) or party_match.group(2) or "").strip()
                if name and name.lower() not in ["system", "journal", "party", "instance"]:
                    party_members.add(name)

            # Extract boss/NPC dialogue
            npc_match = npc_pattern.search(line)
            if npc_match:
                npc_name = (npc_match.group(1) or npc_match.group(2) or "").strip()
                if npc_name:
                    bosses_encountered.add(npc_name)

        return {
            "party_members": sorted(list(party_members)),
            "bosses_encountered": sorted(list(bosses_encountered)),
            "timeline": "\n".join(timeline_items) if timeline_items else "- Instance cleared."
        }

    def _fetch_wowhead_context(self, category: str, entity_id: str) -> Dict[str, Any]:
        """Fetches metadata, location facts, quest text, mobs, and player comments from Wowhead."""
        target_id = entity_id
        if category == "zone" and entity_id in ZONE_ID_MAP:
            target_id = ZONE_ID_MAP[entity_id]

        clean_url_id = requests.utils.quote(str(target_id))
        url = f"https://www.wowhead.com/{category}={clean_url_id}"
        logger.info("[LoreAgent] Fetching Wowhead context & comments from: %s", url)

        try:
            response = self.session.get(url, timeout=10)
            if response.status_code == 200:
                soup = BeautifulSoup(response.text, "html.parser")

                # 1. Extract and sanitize title
                og_title = soup.find("meta", property="og:title")
                raw_title = og_title["content"] if og_title and "content" in og_title.attrs else ""
                clean_name = raw_title.split(" - ")[0].strip()

                if not clean_name or clean_name.startswith("http"):
                    clean_name = f"Unknown {category.capitalize()}"

                # 2. Extract description / quest objectives / lore summary
                og_desc = soup.find("meta", property="og:description")
                lore_summary = (
                    og_desc["content"]
                    if og_desc and "content" in og_desc.attrs
                    else "No official summary available."
                )

                # Quest objective / text block extraction from HTML markup
                quest_objective = ""
                markup_div = soup.find("div", id="markup-objective-1") or soup.find("div", class_="text")
                if markup_div:
                    obj_text = markup_div.text.strip()
                    if obj_text and len(obj_text) > 10:
                        quest_objective = re.sub(r'\s+', ' ', obj_text)[:350]

                # Extract location/zone context if available
                zone_location = clean_name
                if "can be found in" in lore_summary or "located in" in lore_summary:
                    loc_match = re.search(r'(found in|located in)\s+([^.\n]+)', lore_summary, re.IGNORECASE)
                    if loc_match:
                        zone_location = f"{clean_name} ({loc_match.group(2).strip()})"

                # 3. Extract Mobs & Bosses List from Listview script objects
                mobs_and_bosses = []
                listviews = re.findall(r'new Listview\((.*?)\);', response.text, re.DOTALL)
                for lv in listviews:
                    id_match = re.search(r'id:\s*[\'"]([^\'"]+)[\'"]', lv)
                    lv_id = id_match.group(1) if id_match else ""
                    if lv_id in ["npcs", "bosses", "objective-of"]:
                        names = re.findall(r'"name"\s*:\s*"([^"]+)"', lv)
                        for n in names:
                            if n not in mobs_and_bosses and not n.startswith("http"):
                                mobs_and_bosses.append(n)

                boss_mobs_text = ", ".join(mobs_and_bosses[:8]) if mobs_and_bosses else "None explicitly listed."

                # 4. Extract Top User Comments
                extracted_comments = []
                raw_bodies = re.findall(r'"body"\s*:\s*"(.*?)"', response.text)
                for b in raw_bodies:
                    try:
                        clean_c = b.encode('utf-8').decode('unicode_escape', errors='ignore')
                        clean_c = re.sub(r'<[^>]+>', '', clean_c)  # strip HTML tags
                        clean_c = re.sub(r'\s+', ' ', clean_c).strip()
                        if len(clean_c) > 40 and "http" not in clean_c[:30]:
                            extracted_comments.append(clean_c)
                    except Exception:
                        pass

                comments_text = ""
                if extracted_comments:
                    top_slice = extracted_comments[:3]
                    comments_text = " | ".join([f"Player Note: {c[:250]}" for c in top_slice])

                logger.info(
                    "[LoreAgent] Scraped '%s' (mobs/bosses: %d, comments: %d)",
                    clean_name,
                    len(mobs_and_bosses),
                    len(extracted_comments),
                )

                return {
                    "name": clean_name,
                    "zone_location": zone_location,
                    "summary": lore_summary,
                    "quest_objective": quest_objective or lore_summary,
                    "boss_mobs": boss_mobs_text,
                    "player_comments": comments_text or "No player comments recorded."
                }
        except Exception as e:
            logger.warning("[LoreAgent] Failed to fetch Wowhead data for %s=%s: %s", category, entity_id, e)

        return {
            "name": f"Unknown {category.capitalize()}",
            "zone_location": "Unknown Location",
            "summary": "Context unavailable due to network or entity lookup issue.",
            "quest_objective": "Context unavailable.",
            "boss_mobs": "None",
            "player_comments": "No player comments available."
        }

    def draft_journal_entry(self, trigger_type: str, entity_id: str, raw_logs: str) -> str:
        # Map trigger to Wowhead category
        category_map = {
            "QUEST_COMPLETED": "quest",
            "QUEST_ACCEPTED": "quest",
            "NPC_DIALOG": "npc",
            "DUNGEON_SUMMARY": "zone",
            "CUTSCENE": "movie",
        }
        category = category_map.get(trigger_type, "npc")

        # Get current formatted date
        current_date = datetime.now().strftime("%B %d, %Y")

        # Fetch official lore context + player comments + mob lists from Wowhead
        context = self._fetch_wowhead_context(category, entity_id)
        entity_name = context["name"]
        zone_location = context.get("zone_location", entity_name)
        lore_summary = context["summary"]
        quest_objective = context.get("quest_objective", lore_summary)
        boss_mobs = context.get("boss_mobs", "None")
        player_comments = context["player_comments"]

        # GRACEFUL CONTEXT RESOLUTION & ANTI-HALLUCINATION GUARDRAIL:
        if "Unknown" in entity_name:
            if not str(entity_id).isdigit() and len(str(entity_id).strip()) > 2:
                entity_name = str(entity_id).strip()
            else:
                logger.info("[LoreAgent] Context unavailable for entity '%s'. Returning non-hallucinated fallback.", entity_name)
                return (
                    f"Event logged for {entity_name} (ID: {entity_id}). "
                    f"No official historical Warcraft archives or player notes were found in Wowhead records for this entity."
                )

        if "Context unavailable" in lore_summary or "No official summary" in lore_summary:
            lore_summary = f"The perilous trials and battle through {entity_name} recorded by our party."

        # ---------------------------------------------------------------------
        # ROUTE 1: DUNGEON_SUMMARY MULTI-ACT ALGORITHMIC PIPELINE
        # ---------------------------------------------------------------------
        if trigger_type == "DUNGEON_SUMMARY":
            parsed_dungeon = self._parse_dungeon_logs(raw_logs)
            party_members_str = ", ".join(parsed_dungeon["party_members"]) if parsed_dungeon["party_members"] else "None logged"
            bosses_encountered_str = ", ".join(parsed_dungeon["bosses_encountered"]) if parsed_dungeon["bosses_encountered"] else boss_mobs
            timeline_str = parsed_dungeon["timeline"]

            system_prompt = f"""You are writing a personal, in-character journal entry as KEISU, a Horde Monk chronicler in World of Warcraft.

PERSPECTIVE & IMMERSION CONSTRAINTS (STRICT FIRST-PERSON 'I'):
- PERSPECTIVE: You ARE Keisu writing in YOUR OWN private journal. You MUST write strictly in the FIRST-PERSON ('I', 'my', 'we', 'our').
- NEVER write in 3rd person about yourself (NEVER say 'Keisu stood', 'Keisu fought', or 'Keisu's fists').
- NO FOURTH-WALL BREAKING: You live INSIDE Azeroth. You have NO knowledge of video games, game developers, or real-world meta.
- STRICTLY BANNED PHRASES & CONSTRUCTS:
  * NEVER say 'whoever designed this place' or mention game designers/developers.
  * NEVER mention non-Warcraft games or locations (NEVER mention 'Scosglen', 'Diablo', 'Sanctuary', 'StarCraft').
  * NEVER use gaming terms like 'zone', 'guild', 'level', 'picking-pockets', 'spore titan'.
  * NEVER use casual frat slang ('the boys', 'old socks', 'butter through a warm croissant', 'cold keg', 'cheers', 'shoutout to').
- TONE: Serious, atmospheric, grounded, epic high-fantasy chronicle matching Chris Metzen's Warcraft lore writing.

MANDATORY 3-ACT NARRATIVE STRUCTURE:
You MUST structure your first-person journal entry using these exact section headers:

Act I: The Threshold
Set the scene from my perspective as we cross the entrance of {entity_name}. Describe the solemn atmosphere, ancient history, and imminent danger.

Act II: The Struggle
Describe our battle inside the instance. Detail how I used my Chi and martial Monk abilities alongside my companions ({party_members_str}) against the adversaries encountered ({bosses_encountered_str}).

Act III: The Aftermath
Conclude with the defeat of the final adversary and our departure from the conflict, reflecting on the weight of what we accomplished.

FACT-LOCKING & DATE RULES:
1. ONLY reference actual companions, bosses, and World of Warcraft lore elements provided below.
2. Use the date '{current_date}'. Do NOT write literal '[Date]'.
"""
            user_prompt = f"""[CURRENT DATE]: {current_date}
[DUNGEON / LOCATION]: {entity_name} ({zone_location})
[PARSED COMPANIONS IN PARTY]: {party_members_str}
[BOSSES & FOES ENCOUNTERED]: {bosses_encountered_str}
[OFFICIAL WOW LORE CONTEXT]: {lore_summary}
[COMMUNITY LORE NOTES]: {player_comments}
[CHRONOLOGICAL IN-GAME LOGS TIMELINE]:
{timeline_str}

Write my first-person ('I') multi-act epic dungeon chronicle for {entity_name}:"""

        # ---------------------------------------------------------------------
        # ROUTE 2: CHAPTER_SUMMARY QUEST CHAIN BUNDLE
        # ---------------------------------------------------------------------
        elif trigger_type in ["CHAPTER_SUMMARY", "CHAPTER"]:
            system_prompt = f"""You are writing a personal first-person chapter journal entry as KEISU, a Horde Monk adventurer in World of Warcraft.

PERSPECTIVE & IMMERSION:
- Write strictly in the FIRST-PERSON ('I', 'my', 'we').
- NEVER break the fourth wall or mention game mechanics/developers.
- Tone: Serious, grounded epic high-fantasy chronicle in Chris Metzen's style.

CHAPTER STRUCTURE REQUIREMENTS:
1. OVERARCHING NARRATIVE ARC: Weave our arrival, quest milestones, NPC dialogue, and final resolution into a continuous 3-paragraph chapter story.
2. REAL DATE ONLY: Use '{current_date}'. Never write literal '[Date]'.
"""
            user_prompt = f"""[CURRENT DATE]: {current_date}
[QUEST CHAPTER ZONE]: {zone_location}
[CHAPTER QUESTS & EVENTS]: {entity_name} ({raw_logs})
[OFFICIAL WOW LORE CONTEXT]: {lore_summary}
[COMMUNITY WALKTHROUGH NOTES]: {player_comments}

Write my complete, multi-paragraph Chapter Journal Entry for {zone_location}:"""

        # ---------------------------------------------------------------------
        # ROUTE 3: STANDARD QUEST & NPC DIALOG ENTRIES
        # ---------------------------------------------------------------------
        else:
            system_prompt = f"""You are writing a personal first-person journal entry as KEISU, a Horde Monk adventurer in World of Warcraft.

PERSPECTIVE & IMMERSION:
- Write strictly in the FIRST-PERSON ('I', 'my', 'we').
- NEVER break the fourth wall or mention game mechanics, developers, or non-Warcraft games.
- Tone: Epic high-fantasy chronicle matching Chris Metzen's style.

STRICT LORE & FACT LOCKING:
1. ONLY use actual bosses, mobs, and World of Warcraft location facts provided in the context below.
2. PAST-TENSE COMPLETION: Describe the event to its victory conclusion.
3. REAL DATE ONLY: Use '{current_date}'. Never write literal '[Date]'.
"""

            user_prompt = f"""[CURRENT DATE]: {current_date}
[TARGET ENTITY]: {entity_name}
[ZONE & LOCATION CONTEXT]: {zone_location}
[QUEST OBJECTIVE / MOTIVATION]: {quest_objective}
[ALLOWED BOSSES & MOBS]: {boss_mobs}
[OFFICIAL WOW LORE & SUMMARY]: {lore_summary}
[IN-GAME EVENT LOGS]: {raw_logs}

Write my in-character journal entry for this event:"""

        # Generate story via AIRouter
        narrative = self.ai_router.chat(system_prompt, user_prompt)

        # Fail-safe post-processing guardrail for dates
        narrative = re.sub(r'\[Date\]', current_date, narrative, flags=re.IGNORECASE)
        narrative = re.sub(r'\[Insert Date\]', current_date, narrative, flags=re.IGNORECASE)
        narrative = re.sub(r'\[Date Here\]', current_date, narrative, flags=re.IGNORECASE)
        
        # Post-processing cleanup for cliché openings
        narrative = re.sub(r'The (?:stench|air) (?:of [^.]+)?hangs thick[^\n.]*[\n.]*', '', narrative, flags=re.IGNORECASE)

        # Post-processing guardrail for 3rd person slip-ups ("Keisu stood" -> "I stood")
        narrative = re.sub(r'\bKeisu stood\b', 'I stood', narrative, flags=re.IGNORECASE)
        narrative = re.sub(r'\bKeisu fought\b', 'I fought', narrative, flags=re.IGNORECASE)
        narrative = re.sub(r'\bKeisu\'s\b', 'my', narrative, flags=re.IGNORECASE)

        # Strip any meta / fourth-wall breaking sentences if hallucinated
        lines = []
        for line in narrative.splitlines():
            if any(banned in line.lower() for banned in ["whoever designed", "designed this place", "scosglen", "diablo", "game designer"]):
                continue
            lines.append(line)
        narrative = "\n".join(lines)

        return narrative


if __name__ == "__main__":
    # Test simulation block for Magisters' Terrace run
    mock_dungeon_logs = """
[10:15:02] [Zone] Entered Magisters' Terrace
[10:16:45] [Party] [Sliver]: Mind the arcane patrols on the left staircase.
[10:18:10] [NPC DIALOG] Selin Fireheart: More magic... I need more!
[10:18:35] [Completed] Selin Fireheart defeated
[10:22:15] [Party] Apoko: Save your major cooldowns for Kael'thas, his Gravity Lapse is dangerous.
[10:25:30] [Monster Yell] Kael'thas Sunstrider: Don't look so smug! I know what you're thinking, but Tempest Keep was merely a setback!
[10:27:12] [Party] [Sliver]: Intercepting the Phoenix! Stack for heals!
[10:28:40] [Monster Yell] Kael'thas Sunstrider: My demise accomplishes... nothing! The Master will... have... his... way...
[10:29:05] [Completed] Cleared Magisters' Terrace
"""

    logger.info("=== TESTING MAGISTERS' TERRACE DUNGEON SUMMARY PIPELINE ===")
    router = AIRouter(engine_type="auto")
    agent = LoreAgent(router)
    story_output = agent.draft_journal_entry("DUNGEON_SUMMARY", "Magisters' Terrace", mock_dungeon_logs)
    print("\n--- GENERATED MAGISTERS' TERRACE CHRONICLE ---\n")
    print(story_output)
