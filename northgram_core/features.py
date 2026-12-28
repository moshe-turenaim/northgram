"""Pure local reference implementation of NorthGram legitimate features (GPLv2+)."""
import base64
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
    """Feature B: Local-only archive of deleted/edited messages in member chats."""
    def __init__(self, member_chats, enabled=True):
        self.member_chats = set(str(c) for c in member_chats)
        self.enabled = bool(enabled)
        self.entries = []

    def set_enabled(self, enabled):
        self.enabled = bool(enabled)

    def record(self, chat_id, message_id, kind, text, date_iso, sender="", after_text=None, modified_iso=None):
        if not self.enabled or str(chat_id) not in self.member_chats:
            return False
        if kind not in ("deleted", "edited"):
            raise ValueError("kind must be 'deleted' or 'edited'")
        self.entries.append({
            "chat_id": str(chat_id),
            "message_id": int(message_id),
            "kind": kind,
            "text": str(text),
            "after_text": "" if after_text is None else str(after_text),
            "date": str(date_iso),
            "modified_at": str(modified_iso or date_iso),
            "sender": str(sender),
        })
        return True

    def search(self, query="", date_prefix="", kind=None, chat_id=None):
        q = query.lower()
        return [
            e for e in self.entries
            if (not q or q in e["text"].lower() or q in e["after_text"].lower() or q in e["sender"].lower())
            and (not date_prefix or e["date"].startswith(date_prefix))
            and (kind is None or e["kind"] == kind)
            and (chat_id is None or e["chat_id"] == str(chat_id))
        ]

    def cleanup_max_entries(self, max_entries):
        if len(self.entries) <= max_entries:
            return 0
        removed = len(self.entries) - max_entries
        self.entries = self.entries[-max_entries:]
        return removed

    def cleanup_before_date(self, min_date_iso):
        before = len(self.entries)
        self.entries = [e for e in self.entries if e["date"] >= min_date_iso]
        return before - len(self.entries)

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
    def __init__(self, rules=None, enabled=True):
        self.rules = list(rules or [])
        self.enabled = bool(enabled)

    def set_enabled(self, enabled):
        self.enabled = bool(enabled)

    def evaluate(self, msg, hour_utc=None):
        if not self.enabled:
            return {"action": "allow", "reason": "filter_disabled"}
        text = str(msg.get("text", ""))
        sender = str(msg.get("sender", ""))
        channel = str(msg.get("channel", ""))
        has_link = bool(re.search(r"https?://", text))
        media_type = str(msg.get("media", "none"))
        for rule in self.rules:
            action = rule.get("action", "tag")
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

    def add(self, media_kind, title, channel, size_bytes, fingerprint,
            creator="", date_iso="", message_id=0, internal_link=""):
        if media_kind not in ("song", "movie", "book"):
            raise ValueError("media_kind must be song/movie/book")
        if fingerprint in self.items:
            return False
        self.items[fingerprint] = {
            "id": fingerprint,
            "kind": media_kind,
            "title": str(title),
            "creator": str(creator),
            "channel": str(channel),
            "date": str(date_iso),
            "size_bytes": int(size_bytes),
            "message_id": int(message_id),
            "internal_link": str(internal_link),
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

    def search(self, query="", kind=None, favorites_only=False, sort_by="title"):
        q = query.lower()
        res = [
            it for it in self.items.values()
            if (kind is None or it["kind"] == kind)
            and (not favorites_only or it["id"] in self.favorites)
            and (not q or q in it["title"].lower() or q in it["creator"].lower() or q in it["channel"].lower())
        ]
        if sort_by == "date":
            res.sort(key=lambda x: x["date"], reverse=True)
        elif sort_by == "size":
            res.sort(key=lambda x: x["size_bytes"], reverse=True)
        else:
            res.sort(key=lambda x: x["title"].lower())
        return res


class DownloadQueueManager:
    """Legitimate chunked download queue with user concurrency limit (1-3), pause/resume/cancel, retry & SHA-256."""
    def __init__(self, max_concurrent=2):
        self.max_concurrent = max(1, min(3, int(max_concurrent)))
        self.tasks = {}

    def set_max_concurrent(self, limit):
        self.max_concurrent = max(1, min(3, int(limit)))

    def enqueue(self, task_id, filename, total_bytes, priority=5, expected_sha256=""):
        if task_id in self.tasks:
            return False
        self.tasks[task_id] = {
            "id": task_id,
            "filename": str(filename),
            "total_bytes": int(total_bytes),
            "downloaded_bytes": 0,
            "priority": int(priority),
            "status": "queued",
            "speed_bps": 0,
            "error": "",
            "retries": 0,
            "expected_sha256": str(expected_sha256).lower(),
        }
        return True

    def next_runnable(self):
        active = sum(1 for t in self.tasks.values() if t["status"] == "downloading")
        slots = max(0, self.max_concurrent - active)
        queued = [t for t in self.tasks.values() if t["status"] == "queued"]
        queued.sort(key=lambda t: (-t["priority"], t["id"]))
        return queued[:slots]

    def start(self, task_id):
        t = self.tasks.get(task_id)
        if not t or t["status"] not in ("queued", "paused"):
            return False
        if sum(1 for x in self.tasks.values() if x["status"] == "downloading") >= self.max_concurrent:
            return False
        t["status"] = "downloading"
        t["error"] = ""
        return True

    def update_progress(self, task_id, downloaded_bytes, speed_bps=0):
        t = self.tasks.get(task_id)
        if not t or t["status"] != "downloading":
            return None
        t["downloaded_bytes"] = max(0, min(t["total_bytes"], int(downloaded_bytes)))
        t["speed_bps"] = max(0, int(speed_bps))
        pct = (t["downloaded_bytes"] / t["total_bytes"] * 100.0) if t["total_bytes"] > 0 else 100.0
        rem = t["total_bytes"] - t["downloaded_bytes"]
        eta_s = int(rem / t["speed_bps"]) if t["speed_bps"] > 0 else None
        return {"percent": round(pct, 1), "eta_seconds": eta_s}

    def pause(self, task_id):
        t = self.tasks.get(task_id)
        if not t or t["status"] not in ("queued", "downloading"):
            return False
        t["status"] = "paused"
        t["speed_bps"] = 0
        return True

    def resume(self, task_id):
        t = self.tasks.get(task_id)
        if not t or t["status"] != "paused":
            return False
        t["status"] = "queued"
        return True

    def cancel(self, task_id):
        t = self.tasks.get(task_id)
        if not t or t["status"] in ("done", "cancelled"):
            return False
        t["status"] = "cancelled"
        t["speed_bps"] = 0
        return True

    def fail_and_retry(self, task_id, error_msg):
        t = self.tasks.get(task_id)
        if not t:
            return False
        t["status"] = "error"
        t["error"] = str(error_msg)
        t["speed_bps"] = 0
        t["retries"] += 1
        return True

    def complete(self, task_id, actual_sha256=""):
        t = self.tasks.get(task_id)
        if not t:
            return False
        if t["expected_sha256"] and actual_sha256.lower() != t["expected_sha256"]:
            t["status"] = "error"
            t["error"] = "sha256_mismatch"
            return False
        t["downloaded_bytes"] = t["total_bytes"]
        t["status"] = "done"
        t["speed_bps"] = 0
        return True


class ChatLock:
    """Feature F: Local chat lock storing salted PBKDF2-SHA256 PIN hash ONLY."""
    def __init__(self):
        self._locks = {}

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


class EncryptedLocalBackup:
    """Feature H: Password-derived authenticated local backup envelope (zero hardcoded key)."""
    @staticmethod
    def _derive(password, salt):
        key = hashlib.pbkdf2_hmac("sha256", str(password).encode("utf-8"), salt, 100000, dklen=64)
        return key[:32], key[32:]

    @staticmethod
    def _keystream(enc_key, nonce, length):
        out = bytearray()
        counter = 0
        while len(out) < length:
            blk = hashlib.sha256(enc_key + nonce + counter.to_bytes(4, "big")).digest()
            out.extend(blk)
            counter += 1
        return bytes(out[:length])

    @classmethod
    def encrypt(cls, data_dict, password):
        raw = json.dumps(data_dict, ensure_ascii=False).encode("utf-8")
        salt = os.urandom(16)
        nonce = os.urandom(16)
        enc_key, mac_key = cls._derive(password, salt)
        ks = cls._keystream(enc_key, nonce, len(raw))
        ct = bytes(a ^ b for a, b in zip(raw, ks))
        tag = hmac.new(mac_key, salt + nonce + ct, hashlib.sha256).digest()
        return json.dumps({
            "v": 1,
            "salt": base64.b64encode(salt).decode(),
            "nonce": base64.b64encode(nonce).decode(),
            "ct": base64.b64encode(ct).decode(),
            "tag": base64.b64encode(tag).decode(),
        })

    @classmethod
    def decrypt(cls, envelope_json, password):
        env = json.loads(envelope_json)
        salt = base64.b64decode(env["salt"])
        nonce = base64.b64decode(env["nonce"])
        ct = base64.b64decode(env["ct"])
        tag = base64.b64decode(env["tag"])
        enc_key, mac_key = cls._derive(password, salt)
        expected = hmac.new(mac_key, salt + nonce + ct, hashlib.sha256).digest()
        if not hmac.compare_digest(tag, expected):
            raise ValueError("invalid_password_or_tampered_backup")
        ks = cls._keystream(enc_key, nonce, len(ct))
        raw = bytes(a ^ b for a, b in zip(ct, ks))
        return json.loads(raw.decode("utf-8"))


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
