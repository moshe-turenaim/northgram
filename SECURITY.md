# מדיניות אבטחה וסודות — MosheGram

- אין להכניס לקוד, לצ׳אט או למאגר הציבורי: `api_id`, `api_hash`, `keystore`, סיסמאות, טוקנים, מספרי טלפון או קבצי `.session`.
- כל סוד לבניית ה־APK מוזן **אך ורק** דרך GitHub Repository Secrets:
  - `TELEGRAM_API_ID`
  - `TELEGRAM_API_HASH`
  - `KEYSTORE_BASE64`
  - `KEYSTORE_PASSWORD`
  - `KEY_ALIAS`
  - `KEY_PASSWORD`
- **אסור** לחבר חשבון טלגרם ראשי לאפליקציה לפני מעבר מלא של דוח QA והתקנה על מכשיר מבחן/אמולטור.
- סריקת סודות (`scripts/secret_scan.py`) רצה אוטומטית בכל בנייה ב־GitHub Actions.
