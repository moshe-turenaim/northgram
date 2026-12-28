#!/usr/bin/env python3
"""Mock unit tests for NorthGram core features (zero network, zero secrets)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from northgram_core import (
    ReadControlLog,
    DeletedEditedArchive,
    RegexMessageFilter,
    MediaLibraryIndex,
    ChatLock,
    AdvancedLocalSearch,
    DownloadQueueManager,
    EncryptedLocalBackup,
)


class TestNorthGramCore(unittest.TestCase):
    def test_read_control(self):
        rc = ReadControlLog()
        self.assertFalse(rc.on_message_viewed("ch1", 10))
        self.assertFalse(rc.is_read("ch1", 10))
        self.assertTrue(rc.mark_read_explicit("ch1", 10))
        self.assertTrue(rc.is_read("ch1", 10))
        self.assertEqual(len(rc.events), 2)

    def test_deleted_edited_archive_and_cleanup(self):
        ar = DeletedEditedArchive(member_chats=["ch1"])
        self.assertFalse(ar.record("stranger", 1, "deleted", "no", "2026-12-26"))
        self.assertTrue(ar.record("ch1", 2, "deleted", "שלום עולם", "2026-12-26", "משה"))
        self.assertTrue(ar.record("ch1", 3, "edited", "לפני", "2026-12-20", "דוד", after_text="אחרי"))
        ar.set_enabled(False)
        self.assertFalse(ar.record("ch1", 4, "deleted", "ignored", "2026-12-27"))
        ar.set_enabled(True)
        self.assertEqual(len(ar.search(query="אחרי")), 1)
        self.assertEqual(ar.cleanup_before_date("2026-12-25"), 1)
        self.assertIn("שלום עולם", ar.export_json())
        self.assertTrue(ar.delete_entry("ch1", 2))
        self.assertEqual(len(ar.search(query="שלום")), 0)

    def test_regex_filter_and_toggle(self):
        flt = RegexMessageFilter([
            {"pattern": r"פרסומת|ספאם", "action": "hide", "reason": "מילת ספאם"},
            {"block_links": True, "action": "blur", "reason": "מכיל קישור"},
            {"quiet_hours": (23, 6), "action": "tag", "reason": "שעות שקט"},
        ])
        self.assertEqual(flt.evaluate({"text": "זוהי פרסומת"}, hour_utc=12)["action"], "hide")
        self.assertEqual(flt.evaluate({"text": "בדוק https://example.com"}, hour_utc=12)["action"], "blur")
        self.assertEqual(flt.evaluate({"text": "הודעת לילה"}, hour_utc=2)["action"], "tag")
        self.assertEqual(flt.evaluate({"text": "הודעה רגילה"}, hour_utc=12)["action"], "allow")
        flt.set_enabled(False)
        self.assertEqual(flt.evaluate({"text": "זוהי פרסומת"}, hour_utc=12)["action"], "allow")

    def test_media_library_dedup_and_sort(self):
        lib = MediaLibraryIndex()
        self.assertTrue(lib.add("book", "ספר טוב", "books_ch", 1200, "fp1", creator="מחבר א", date_iso="2026-12-20", message_id=101, internal_link="https://t.me/books_ch/101"))
        self.assertFalse(lib.add("book", "ספר טוב כפול", "books_ch", 1200, "fp1"))
        self.assertTrue(lib.add("song", "ניגון", "music_ch", 5000, "fp2", creator="זמר", date_iso="2026-12-28", message_id=202))
        self.assertTrue(lib.toggle_favorite("fp1"))
        self.assertTrue(lib.add_to_collection("לסופש", "fp1"))
        self.assertEqual(len(lib.search(query="מחבר", kind="book", favorites_only=True)), 1)
        self.assertEqual(lib.search(sort_by="size")[0]["id"], "fp2")

    def test_download_queue_manager(self):
        q = DownloadQueueManager(max_concurrent=2)
        self.assertTrue(q.enqueue("d1", "book.pdf", 1000, priority=3, expected_sha256="abc123"))
        self.assertTrue(q.enqueue("d2", "song.mp3", 500, priority=8))
        self.assertTrue(q.enqueue("d3", "doc.pdf", 400, priority=1))
        self.assertEqual([t["id"] for t in q.next_runnable()], ["d2", "d1"])
        self.assertTrue(q.start("d2"))
        self.assertTrue(q.start("d1"))
        self.assertFalse(q.start("d3"))
        prog = q.update_progress("d2", 250, speed_bps=50)
        self.assertEqual(prog["percent"], 50.0)
        self.assertEqual(prog["eta_seconds"], 5)
        self.assertTrue(q.pause("d2"))
        self.assertTrue(q.resume("d2"))
        self.assertFalse(q.complete("d1", actual_sha256="wrong"))
        self.assertTrue(q.complete("d1", actual_sha256="abc123"))
        self.assertTrue(q.cancel("d3"))

    def test_chat_lock_hashed_pin(self):
        lock = ChatLock()
        lock.set_pin("private_chat", "4829")
        self.assertTrue(lock.is_locked("private_chat"))
        self.assertTrue(lock.verify_pin("private_chat", "4829"))
        self.assertFalse(lock.verify_pin("private_chat", "1111"))
        self.assertNotIn("4829", repr(lock._locks))

    def test_encrypted_local_backup(self):
        data = {"filters": [{"pattern": "ספאם"}], "favorites": ["fp1"]}
        blob = EncryptedLocalBackup.encrypt(data, "UserChosenPass!9")
        self.assertNotIn("ספאם", blob)
        self.assertEqual(EncryptedLocalBackup.decrypt(blob, "UserChosenPass!9"), data)
        with self.assertRaises(ValueError):
            EncryptedLocalBackup.decrypt(blob, "wrong-password")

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
