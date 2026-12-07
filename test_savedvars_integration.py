"""
test_savedvars_integration.py

Automated test suite verifying:
1. Flask endpoint GET /api/log_events correctly parses Keisu's CaptainsLog.lua SavedVariables.
2. Keisu's actual logged quests (Initiation Day, Roots Above All, Traditional Duties, A Burning Journey Through Time),
   dungeons/zones (Magisters' Terrace, Harandar), and NPCs (Wretched Skulker, Wretched Husk) are returned.
3. LoreAgent successfully drafts a 5-stage RPG journal entry for 'Initiation Day' (ID 90957) or 'Magisters' Terrace'.
"""

import sys
import os
import json
import unittest

from app import app, get_categorized_log_events
from ai_router import AIRouter
from lore_agent import LoreAgent


class TestSavedVariablesIntegration(unittest.TestCase):

    def setUp(self):
        self.client = app.test_client()

    def test_log_events_endpoint(self):
        """Test GET /api/log_events returns Keisu's actual SavedVariables data."""
        response = self.client.get("/api/log_events")
        self.assertEqual(response.status_code, 200)

        data = json.loads(response.data)
        self.assertTrue(data.get("saved_variables_found"), "SavedVariables CaptainsLog.lua was not found!")
        
        events = data.get("events", {})
        self.assertIn("QUEST", events)
        self.assertIn("DUNGEON", events)
        self.assertIn("NPC", events)

        # Check Quests
        quest_names = [q["name"] for q in events["QUEST"]]
        quest_ids = [q["id"] for q in events["QUEST"]]

        self.assertIn("Initiation Day", quest_names)
        self.assertIn("90957", quest_ids)
        self.assertIn("Roots Above All", quest_names)
        self.assertIn("Traditional Duties", quest_names)
        self.assertIn("A Burning Journey Through Time", quest_names)

        # Check Dungeons / Zones
        dungeon_names = [d["name"] for d in events["DUNGEON"]]
        self.assertIn("Magisters' Terrace", dungeon_names)
        self.assertIn("Harandar", dungeon_names)

        # Check NPCs
        npc_names = [n["name"] for n in events["NPC"]]
        self.assertIn("Wretched Skulker", npc_names)
        self.assertIn("Wretched Husk", npc_names)

        print("\n[SUCCESS] GET /api/log_events correctly returned Keisu's actual logged events:")
        print(f"  - Quests found: {len(quest_names)} ({', '.join(quest_names[:4])})")
        print(f"  - Dungeons found: {len(dungeon_names)} ({', '.join(dungeon_names)})")
        print(f"  - NPCs found: {len(npc_names)} ({', '.join(npc_names[:4])})")

    def test_draft_journal_entry_initiation_day(self):
        """Test LoreAgent drafting entry for Keisu's real quest 'Initiation Day' (ID 90957)."""
        router = AIRouter(engine_type="auto")
        agent = LoreAgent(router)

        narrative = agent.draft_journal_entry(
            trigger_type="QUEST_COMPLETED",
            entity_id="90957",
            raw_logs="Logged quest Initiation Day (ID #90957) [Accepted, Completed] in Harandar (Har'mara)"
        )

        self.assertIsNotNone(narrative)
        self.assertGreater(len(narrative), 100)
        self.assertNotIn("Context unavailable", narrative)
        
        print("\n[SUCCESS] LoreAgent drafted entry for 'Initiation Day' (ID 90957):")
        print(narrative[:300] + "...\n")

    def test_draft_journal_entry_magisters_terrace(self):
        """Test LoreAgent drafting entry for Keisu's real zone 'Magisters\' Terrace'."""
        router = AIRouter(engine_type="auto")
        agent = LoreAgent(router)

        narrative = agent.draft_journal_entry(
            trigger_type="DUNGEON_SUMMARY",
            entity_id="Magisters' Terrace",
            raw_logs="Explored Magisters' Terrace with subzones: Grand Magister's Asylum, Observation Grounds, The Assembly Chamber"
        )

        self.assertIsNotNone(narrative)
        self.assertGreater(len(narrative), 100)

        print("[SUCCESS] LoreAgent drafted entry for 'Magisters\' Terrace':")
        print(narrative[:300] + "...\n")


if __name__ == "__main__":
    unittest.main()
