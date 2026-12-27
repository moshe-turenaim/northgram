#!/usr/bin/env python3
"""Mock unit tests for MosheGram core features (zero network, zero secrets)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from moshegram_core import (
    ReadControlLog,
    DeletedEditedArchive,
    RegexMessageFilter,
    MediaLibraryIndex,
    ChatLock,
    AdvancedLocalSearch,
)


class TestMosheGramCore(unittest.TestCase):
    def test_read_control(self):
        rc = ReadControlLog()
        self.assertFalse(rc.on_message_viewed("ch1", 10))
        self.assertFalse(rc.is_read("ch1", 10))
        self.assertTrue(rc.mark_read_explicit("ch1", 10))
        self.assertTrue(rc.is_read("ch1", 10))
        self.assertEqual(len(rc.events), 2)

    def test_deleted_edited_archive(self):
        ar = DeletedEditedArchive(member_chats=["ch1"])
        self.assertFalse(ar.record("stranger", 1, "deleted", "no", "2026-12-26"))
        self.assertTrue(ar.record("ch1", 2, "deleted", "שלום עולם", "2026-12-26", "משה"))
        self.assertTrue(ar.record("ch1", 3, "edited", "הודעה ערוכה", "2026-12-25", "דוד"))
        self.assertEqual(len(ar.search(query="שלום")), 1)
        self.assertEqual(len(ar.search(date_prefix="2026-12-25")), 1)
        self.assertIn("שלום עולם", ar.export_json())
        self.assertTrue(ar.delete_entry("ch1", 2))
        self.assertEqual(len(ar.search(query="שלום")), 0)

    def test_regex_filter(self):
        flt = RegexMessageFilter([
            {"pattern": r"פרסומת|ספאם", "action": "hide", "reason": "מילת ספאם"},
            {"block_links": True, "action": "blur", "reason": "מכיל קישור"},
            {"quiet_hours": (23, 6), "action": "tag", "reason": "שעות שקט"},
        ])
        r1 = flt.evaluate({"text": "זוהי פרסומת"}, hour_utc=12)
        self.assertEqual(r1["action"], "hide")
        r2 = flt.evaluate({"text": "בדוק https://example.com"}, hour_utc=12)
        self.assertEqual(r2["action"], "blur")
        r3 = flt.evaluate({"text": "הודעת לילה"}, hour_utc=2)
        self.assertEqual(r3["action"], "tag")
        r4 = flt.evaluate({"text": "הודעה רגילה"}, hour_utc=12)
        self.assertEqual(r4["action"], "allow")

    def test_media_library_dedup(self):
        lib = MediaLibraryIndex()
        self.assertTrue(lib.add("book", "ספר טוב", "books_ch", 1200, "fp1"))
        self.assertFalse(lib.add("book", "ספר טוב כפול", "books_ch", 1200, "fp1"))
        self.assertTrue(lib.toggle_favorite("fp1"))
        self.assertTrue(lib.add_to_collection("לסופש", "fp1"))
        self.assertEqual(len(lib.search(query="טוב", kind="book")), 1)

    def test_chat_lock_hashed_pin(self):
        lock = ChatLock()
        lock.set_pin("private_chat", "4829")
        self.assertTrue(lock.is_locked("private_chat"))
        self.assertTrue(lock.verify_pin("private_chat", "4829"))
        self.assertFalse(lock.verify_pin("private_chat", "1111"))
        self.assertNotIn("4829", repr(lock._locks))

    def test_advanced_local_search(self):
        msgs = [
            {"text": "חוזה דירה", "sender": "עו״ד", "channel": "legal", "date": "2026-12-20", "media": "doc"},
            {"text": "תמונה מהטיול", "sender": "דוד", "channel": "family", "date": "2026-12-24", "media": "photo"},
        ]
        res = AdvancedLocalSearch.search(msgs, query="חוזה", channel="legal", date_from="2026-12-19", media="doc")
        self.assertEqual(len(res), 1)
        self.assertEqual(res[0]["sender"], "עו״ד")


if __name__ == "__main__":
    unittest.main(verbosity=2)
