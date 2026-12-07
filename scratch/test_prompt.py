import sys
from ai_router import AIRouter
from lore_agent import LoreAgent

router = AIRouter(engine_type="auto")
agent = LoreAgent(router)

print("=== TEST 1: The Blood Furnace (zone=3714) ===")
story1 = agent.draft_journal_entry("DUNGEON_SUMMARY", "3714", "Defeated Keli'dan the Breaker in Blood Furnace")
print(story1)
print("\n" + "="*50 + "\n")

print("=== TEST 2: The Tome of Divinity (quest=1643) ===")
story2 = agent.draft_journal_entry("QUEST_COMPLETED", "1643", "Turned in Tome of Divinity to Stormwind Cathedral")
print(story2)
print("\n" + "="*50 + "\n")

print("=== TEST 3: Warp Splinter (npc=17977) ===")
story3 = agent.draft_journal_entry("NPC_DIALOG", "17977", "Engaged Warp Splinter in battle")
print(story3)
