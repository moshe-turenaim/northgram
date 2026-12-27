# NorthGram — לקוח טלגרם עצמאי (קוד פתוח, GPL v2+)

> **בסיס רשמי ומקור:** מבוסס על קוד המקור הפתוח והרשמי של Telegram for Android  
> (`https://github.com/TelegramMessenger/Telegram-Android` / `https://github.com/DrKLO/Telegram`), ברישיון **GNU GPL v2 or later**.  
> **אין שום קוד של TjGram**, אין קשר מסחרי ל־Telegram FZ-LLC, ואין מפתחות או סודות במאגר.

## עקרונות ברזל
- **שם, חבילה, אייקון וחתימה עצמאיים:** `NorthGram` (`com.northgram.app`).
- **מפתחות משלנו בלבד:** `api_id` ו־`api_hash` נמשכים **רק** מ־GitHub Secrets (`my.telegram.org`), לעולם לא מהקוד הרשמי של טלגרם ולא בצ׳אט.
- **פרטיות והרשאות מינימליות:** בלי אנליטיקה, בלי שרת חיצוני שלנו, וכל הנתונים המקומיים נשמרים במכשיר בלבד.
- **בנייה ב־GitHub Actions (חינמי, מאגר ציבורי):** עומד אוטומטית בדרישת GPL v2+ לפרסום קוד המקור המלא ולא מעמיס על ההירו־בוק.

## מה כבר קיים ומאומת בשלד
- `LICENSE`, `SECURITY.md`, `.gitignore` קשיח.
- `docs/FEATURES-AND-PERMISSIONS-he.md` — מפרט היכולות הלגיטימיות (א׳–ט׳), מה בחוץ, וטבלת הרשאות מינימלית.
- `northgram_core/` — מימוש ייחוס מקומי ומבודד לליבת היכולות (שליטת קריאה, ארכיון מחוק/ערוך, מסנן regex, אינדקס ספריית מדיה, נעילת צ׳אט ב־SHA-256 עם מלח, וחיפוש מתקדם מקומי) + `tests/test_core.py`.
- `scripts/audit_manifest.py` — בודק אוטומטית ש־`AndroidManifest.xml` לא כולל הרשאות אסורות.
- `scripts/secret_scan.py` — סריקת סודות אוטומטית בקוד.
- `.github/workflows/build-northgram.yml` — צינור בנייה Release חתום ב־GitHub Actions עם חישוב גודל ו־`SHA256`.

## איך מפעילים בניית APK חתום (לאחר חיבור GitHub)
1. צור מאגר **ציבורי** חדש בחשבון ה־GitHub שלך (למשל `northgram`), ודחוף את התיקייה הזו.
2. הגדר ב־`Settings → Secrets and variables → Actions` את 6 הסודות:
   - `TELEGRAM_API_ID`
   - `TELEGRAM_API_HASH`
   - `KEYSTORE_BASE64`
   - `KEYSTORE_PASSWORD`
   - `KEY_ALIAS`
   - `KEY_PASSWORD`
3. הרץ את ה־workflow **`Build NorthGram APK`** ידנית (`workflow_dispatch`) או בדחיפה ל־`main`.
4. הורד את ה־Artifact הכולל קובץ `NorthGram-release.apk`, קובץ `SHA256SUMS.txt` ודוח הרשאות/בדיקות.

## הרצת בדיקות מקומיות
```bash
python3 tests/test_core.py
python3 scripts/secret_scan.py .
```
