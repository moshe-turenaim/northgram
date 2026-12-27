"""Pure local reference implementation of NorthGram legitimate features (GPLv2+)."""
import hashlib
import hmac
import json
import os
import re
from datetime import datetime, timezone


class ReadControlLog:
    """Feature A: Never mark read without explicit user action; keep local action log."""
    def __init__(self):
        self.events = []
        self.read_ids = set()

    def on_message_viewed(self, chat_id, message_id):
        # Viewing alone does NOT mark read!
        self.events.append({
            "action": "viewed_kept_unread",
            "chat_id": str(chat_id),
            "message_id": int(message_id),
            "ts": datetime.now(timezone.utc).isoformat(),
        })
        return False

    def mark_read_explicit(self, chat_id, message_id):
        key = (str(chat_id), int(message_id))
        self.read_ids.add(key)
        self.events.append({
            "action": "marked_read_explicit",
            "chat_id": str(chat_id),
            "message_id": int(message_id),
            "ts": datetime.now(timezone.utc).isoformat(),
        })
        return True

    def is_read(self, chat_id, message_id):
        return (str(chat_id), int(message_id)) in self.read_ids


class DeletedEditedArchive:
    """Feature B: Local-only archive of deleted/edited messages in chats the user belongs to."""
    def __init__(self, member_chats):
        self.member_chats = set(str(c) for c in member_chats)
        self.entries = []

    def record(self, chat_id, message_id, kind, text, date_iso, sender=""):
        if str(chat_id) not in self.member_chats:
            return False  # Strictly ignore chats the user is NOT a member of
        if kind not in ("deleted", "edited"):
            raise ValueError("kind must be 'deleted' or 'edited'")
        self.entries.append({
            "chat_id": str(chat_id),
            "message_id": int(message_id),
            "kind": kind,
            "text": str(text),
            "date": str(date_iso),
            "sender": str(sender),
        })
        return True

    def search(self, query="", date_prefix="", kind=None):
        q = query.lower()
        return [
            e for e in self.entries
            if (not q or q in e["text"].lower() or q in e["sender"].lower())
            and (not date_prefix or e["date"].startswith(date_prefix))
            and (kind is None or e["kind"] == kind)
        ]

    def delete_entry(self, chat_id, message_id):
        before = len(self.entries)
        self.entries = [
            e for e in self.entries
            if not (e["chat_id"] == str(chat_id) and e["message_id"] == int(message_id))
        ]
        return len(self.entries) < before

    def export_json(self):
        return json.dumps(self.entries, ensure_ascii=False, indent=2)


class RegexMessageFilter:
    """Feature C: Regex/word/sender/channel/link/media/quiet-hours filter with reason per action."""
    def __init__(self, rules=None):
        self.rules = list(rules or [])

    def evaluate(self, msg, hour_utc=None):
        text = str(msg.get("text", ""))
        sender = str(msg.get("sender", ""))
        channel = str(msg.get("channel", ""))
        has_link = bool(re.search(r"https?://", text))
        media_type = str(msg.get("media", "none"))

        for rule in self.rules:
            action = rule.get("action", "tag")  # hide | blur | tag
            reason = rule.get("reason", "matched_rule")
            if "quiet_hours" in rule and hour_utc is not None:
                start_h, end_h = rule["quiet_hours"]
                in_quiet = (start_h <= hour_utc < end_h) if start_h < end_h else (hour_utc >= start_h or hour_utc < end_h)
                if in_quiet:
                    return {"action": action, "reason": reason}
            if "sender" in rule and rule["sender"] == sender:
                return {"action": action, "reason": reason}
            if "channel" in rule and rule["channel"] == channel:
                return {"action": action, "reason": reason}
            if rule.get("block_links") and has_link:
                return {"action": action, "reason": reason}
            if "media" in rule and rule["media"] == media_type:
                return {"action": action, "reason": reason}
            if "pattern" in rule and re.search(rule["pattern"], text, re.I):
                return {"action": action, "reason": reason}
        return {"action": "allow", "reason": "no_rule_matched"}


class MediaLibraryIndex:
    """Feature D: Metadata-only index for songs/movies/books from member channels with dedup."""
    def __init__(self):
        self.items = {}
        self.favorites = set()
        self.collections = {}

    def add(self, media_kind, title, channel, size_bytes, fingerprint):
        if media_kind not in ("song", "movie", "book"):
            raise ValueError("media_kind must be song/movie/book")
        if fingerprint in self.items:
            return False  # Dedup!
        self.items[fingerprint] = {
            "id": fingerprint,
            "kind": media_kind,
            "title": str(title),
            "channel": str(channel),
            "size_bytes": int(size_bytes),
        }
        return True

    def toggle_favorite(self, item_id):
        if item_id in self.favorites:
            self.favorites.remove(item_id)
            return False
        if item_id in self.items:
            self.favorites.add(item_id)
            return True
        return False

    def add_to_collection(self, name, item_id):
        if item_id not in self.items:
            return False
        self.collections.setdefault(name, set()).add(item_id)
        return True

    def search(self, query="", kind=None):
        q = query.lower()
        return [
            it for it in self.items.values()
            if (kind is None or it["kind"] == kind)
            and (not q or q in it["title"].lower() or q in it["channel"].lower())
        ]


class ChatLock:
    """Feature F: Local chat lock storing salted SHA-256 PIN hash ONLY (never plaintext)."""
    def __init__(self):
        self._locks = {}  # chat_id -> (salt_hex, digest_hex)

    def set_pin(self, chat_id, pin):
        salt = os.urandom(16)
        digest = hashlib.pbkdf2_hmac("sha256", str(pin).encode("utf-8"), salt, 100000)
        self._locks[str(chat_id)] = (salt.hex(), digest.hex())

    def verify_pin(self, chat_id, pin):
        rec = self._locks.get(str(chat_id))
        if not rec:
            return True
        salt_hex, expected_hex = rec
        digest = hashlib.pbkdf2_hmac("sha256", str(pin).encode("utf-8"), bytes.fromhex(salt_hex), 100000)
        return hmac.compare_digest(digest.hex(), expected_hex)

    def is_locked(self, chat_id):
        return str(chat_id) in self._locks


class AdvancedLocalSearch:
    """Feature G: Local advanced search by query, sender, channel, date range, and media type."""
    @staticmethod
    def search(messages, query="", sender=None, channel=None, date_from=None, date_to=None, media=None):
        q = query.lower()
        out = []
        for m in messages:
            if q and q not in str(m.get("text", "")).lower():
                continue
            if sender and m.get("sender") != sender:
                continue
            if channel and m.get("channel") != channel:
                continue
            d = str(m.get("date", ""))
            if date_from and d < date_from:
                continue
            if date_to and d > date_to:
                continue
            if media and m.get("media", "none") != media:
                continue
            out.append(m)
        return out
