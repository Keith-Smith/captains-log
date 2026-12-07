"""
chat_tailer.py

Real-Time WoWChatLog.txt Tailer for Captain's Log AI Bridge.
Continuously monitors World of Warcraft chat logs in a background daemon thread,
detecting <CLOG_TRIGGER: ...> events and firing callbacks without requiring /reload.
"""

from __future__ import annotations

import os
import re
import threading
import time
from typing import Callable, Optional


class WoWLogTailer:
    """
    Monitors a World of Warcraft chat log file (WoWChatLog.txt) in real-time.
    Seeks to the end of the file on launch and triggers a user callback whenever
    a custom trigger matching <CLOG_TRIGGER: (.*?)> is encountered.
    """

    def __init__(self, log_path: str, callback_function: Callable[[str], None]) -> None:
        """
        Initializes the WoWLogTailer.

        Args:
            log_path (str): Absolute or relative file path to WoWChatLog.txt.
            callback_function (Callable[[str], None]): Function called when a trigger is matched.
        """
        self.log_path = log_path
        self.callback = callback_function
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None

        # Regex pattern matching <CLOG_TRIGGER: TRIGGER_NAME>
        self.trigger_pattern = re.compile(r"<CLOG_TRIGGER:\s*(.*?)>")

    def _tail_file(self) -> None:
        """
        Private worker loop executed in a background daemon thread.
        Handles missing log files gracefully, seeks to EOF on start,
        and polls for newly appended lines.
        """
        print(f"[WoWLogTailer] Monitoring log file: {self.log_path}")

        file_handle = None
        # 1. Graceful File Wait Loop
        while not self._stop_event.is_set():
            if os.path.exists(self.log_path):
                try:
                    file_handle = open(self.log_path, "r", encoding="utf-8", errors="ignore")
                    # Immediately seek to the end of the file (ignore historical lines)
                    file_handle.seek(0, os.SEEK_END)
                    print(f"[WoWLogTailer] Successfully opened log file and seeked to EOF.")
                    break
                except Exception as err:
                    print(f"[WoWLogTailer] Log file found but unreadable: {err}. Retrying in 1s...")
            else:
                print(f"[WoWLogTailer] Waiting for WoWChatLog.txt at '{self.log_path}'...")
            
            time.sleep(1.0)

        if not file_handle:
            return

        # 2. Continuous Tail & Trigger Detection Loop
        try:
            while not self._stop_event.is_set():
                line = file_handle.readline()
                if not line:
                    time.sleep(0.5)
                    continue

                # Parse line against trigger regex pattern
                match = self.trigger_pattern.search(line)
                if match:
                    extracted_trigger = match.group(1).strip()
                    print(f"[WoWLogTailer] Trigger Detected: '{extracted_trigger}'")
                    if self.callback:
                        try:
                            self.callback(extracted_trigger)
                        except Exception as cb_err:
                            print(f"[WoWLogTailer] Error in callback execution: {cb_err}")
        finally:
            if file_handle and not file_handle.closed:
                file_handle.close()
                print("[WoWLogTailer] Closed log file handle.")

    def start(self) -> None:
        """
        Launches the log tailer worker thread as a background daemon.
        """
        if self._thread and self._thread.is_alive():
            print("[WoWLogTailer] Tailer thread is already running.")
            return

        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._tail_file,
            daemon=True,
            name="WoWLogTailerDaemon"
        )
        self._thread.start()
        print("[WoWLogTailer] Background daemon thread started.")

    def stop(self) -> None:
        """
        Signals the background thread to stop and waits for shutdown.
        """
        print("[WoWLogTailer] Stopping log tailer daemon...")
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)
        print("[WoWLogTailer] Tailer stopped successfully.")


if __name__ == "__main__":
    # Standalone Demo & Test Routine
    test_log_file = "test_WoWChatLog.txt"

    def sample_callback(trigger: str) -> None:
        print(f"--> [CALLBACK FIRED] Trigger Received: {trigger}")

    # Create dummy log file
    with open(test_log_file, "w", encoding="utf-8") as f:
        f.write("7/30 23:00:00.000 [Historical Chat Line 1]\n")
        f.write("7/30 23:00:01.000 [Historical Chat Line 2]\n")

    print("--- Initializing WoWLogTailer Demo ---")
    tailer = WoWLogTailer(test_log_file, sample_callback)
    tailer.start()

    time.sleep(1.0)

    print("\n--- Simulating Real-Time WoW Chat Entries ---")
    with open(test_log_file, "a", encoding="utf-8") as f:
        f.write("7/30 23:10:00.123 [Local]: Hello Azeroth!\n")
        f.flush()
        time.sleep(0.5)

        f.write("7/30 23:10:02.456 [Local]: <CLOG_TRIGGER: DUNGEON_SUMMARY>\n")
        f.flush()
        time.sleep(0.5)

        f.write("7/30 23:10:05.789 [Local]: <CLOG_TRIGGER: LORE_EXPLANATION>\n")
        f.flush()

    time.sleep(1.5)
    tailer.stop()

    # Clean up test file
    if os.path.exists(test_log_file):
        os.remove(test_log_file)
