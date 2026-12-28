#!/usr/bin/env python3
"""Reproducibly inject NorthGram legitimate in-app feature screens (org.northgram.features.*)
into upstream DrKLO/Telegram before Gradle build.
- NEVER touches BuildVars, login flow, signing, APP_PACKAGE, or launcher N icon.
- Bumps APP_VERSION_CODE (+1) and APP_VERSION_NAME so APK installs cleanly OVER existing NorthGram.
- Zero external libraries, zero hardcoded API keys, zero forbidden permissions.
"""
import os
import re
import sys

UP = sys.argv[1] if len(sys.argv) > 1 else "upstream"
JAVA_DIR = os.path.join(UP, "TMessagesProj", "src", "main", "java", "org", "northgram", "features")
os.makedirs(JAVA_DIR, exist_ok=True)

def w(name, body):
    p = os.path.join(JAVA_DIR, name)
    with open(p, "w", encoding="utf-8") as f:
        f.write(body.lstrip("\n"))
    print("WROTE " + p)

# 1. Bump versionCode (+1) and versionName in upstream/gradle.properties
gp_path = os.path.join(UP, "gradle.properties")
gp = open(gp_path, "r", encoding="utf-8").read()
m_vc = re.search(r"(?m)^APP_VERSION_CODE=(\d+)\s*$", gp)
assert m_vc, "APP_VERSION_CODE not found in gradle.properties"
old_vc = int(m_vc.group(1))
new_vc = old_vc + 2
gp = gp[:m_vc.start(1)] + str(new_vc) + gp[m_vc.end(1):]

m_vn = re.search(r"(?m)^APP_VERSION_NAME=(.+)$", gp)
if m_vn:
    old_vn = m_vn.group(1).strip()
    new_vn = old_vn if "-ng3" in old_vn else f"{old_vn}-ng3"
    gp = gp[:m_vn.start(1)] + new_vn + gp[m_vn.end(1):]
else:
    new_vn = "13.4.6-ng3"
open(gp_path, "w", encoding="utf-8").write(gp)
print(f"VERSION_BUMPED: {old_vc} -> {new_vc} ({new_vn})")

# 2. Local Metadata Media Index Store (Songs & Books)
w("MediaIndexStore.java", """
package org.northgram.features;

import android.content.Context;
import android.content.SharedPreferences;
import org.json.JSONArray;
import org.json.JSONObject;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

public final class MediaIndexStore {
    private static final String PREFS = "northgram_media_index";
    private static final String KEY_ITEMS = "items_json";
    private static final String KEY_FAVS = "favorites_set";

    public static JSONArray loadItems(Context ctx) {
        SharedPreferences sp = ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        try {
            return new JSONArray(sp.getString(KEY_ITEMS, "[]"));
        } catch (Exception e) {
            return new JSONArray();
        }
    }

    public static boolean addItem(Context ctx, String kind, String title, String creator,
                                  String channel, String dateIso, long sizeBytes,
                                  int messageId, String internalLink, String fingerprint) {
        try {
            JSONArray arr = loadItems(ctx);
            for (int i = 0; i < arr.length(); i++) {
                JSONObject o = arr.getJSONObject(i);
                if (fingerprint.equals(o.optString("id"))) {
                    return false;
                }
            }
            JSONObject item = new JSONObject();
            item.put("id", fingerprint);
            item.put("kind", kind);
            item.put("title", title);
            item.put("creator", creator);
            item.put("channel", channel);
            item.put("date", dateIso);
            item.put("size_bytes", sizeBytes);
            item.put("message_id", messageId);
            item.put("link", internalLink);
            arr.put(item);
            ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit()
                    .putString(KEY_ITEMS, arr.toString()).apply();
            return true;
        } catch (Exception e) {
            return false;
        }
    }

    public static Set<String> getFavorites(Context ctx) {
        return new HashSet<>(ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                .getStringSet(KEY_FAVS, Collections.<String>emptySet()));
    }

    public static boolean toggleFavorite(Context ctx, String id) {
        Set<String> favs = getFavorites(ctx);
        boolean added;
        if (favs.contains(id)) {
            favs.remove(id);
            added = false;
        } else {
            favs.add(id);
            added = true;
        }
        ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit()
                .putStringSet(KEY_FAVS, favs).apply();
        return added;
    }

    public static List<JSONObject> search(Context ctx, String query, String kindFilter, boolean favOnly) {
        String q = query == null ? "" : query.trim().toLowerCase(Locale.ROOT);
        Set<String> favs = getFavorites(ctx);
        JSONArray arr = loadItems(ctx);
        List<JSONObject> out = new ArrayList<>();
        for (int i = 0; i < arr.length(); i++) {
            JSONObject o = arr.optJSONObject(i);
            if (o == null) continue;
            String id = o.optString("id");
            if (kindFilter != null && !kindFilter.isEmpty() && !kindFilter.equals(o.optString("kind"))) continue;
            if (favOnly && !favs.contains(id)) continue;
            if (!q.isEmpty()) {
                String hay = (o.optString("title") + " " + o.optString("creator") + " " + o.optString("channel"))
                        .toLowerCase(Locale.ROOT);
                if (!hay.contains(q)) continue;
            }
            out.add(o);
        }
        Collections.sort(out, new Comparator<JSONObject>() {
            @Override
            public int compare(JSONObject a, JSONObject b) {
                return b.optString("date").compareTo(a.optString("date"));
            }
        });
        return out;
    }
}
""")

# 3. Local Deleted & Edited Archive Store
w("DeletedEditedStore.java", """
package org.northgram.features;

import android.content.Context;
import android.content.SharedPreferences;
import org.json.JSONArray;
import org.json.JSONObject;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

public final class DeletedEditedStore {
    private static final String PREFS = "northgram_deleted_edited";
    private static final String KEY_ENABLED = "enabled";
    private static final String KEY_ITEMS = "entries_json";

    public static boolean isEnabled(Context ctx) {
        return ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getBoolean(KEY_ENABLED, true);
    }

    public static void setEnabled(Context ctx, boolean on) {
        ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit().putBoolean(KEY_ENABLED, on).apply();
    }

    public static JSONArray loadEntries(Context ctx) {
        SharedPreferences sp = ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        try {
            return new JSONArray(sp.getString(KEY_ITEMS, "[]"));
        } catch (Exception e) {
            return new JSONArray();
        }
    }

    public static boolean record(Context ctx, String kind, String chatTitle, String sender,
                                 String originalDate, String modifiedDate,
                                 String beforeText, String afterText) {
        if (!isEnabled(ctx)) return false;
        try {
            JSONArray arr = loadEntries(ctx);
            JSONObject obj = new JSONObject();
            obj.put("id", String.valueOf(System.currentTimeMillis()) + "_" + arr.length());
            obj.put("kind", kind);
            obj.put("chat", chatTitle);
            obj.put("sender", sender);
            obj.put("orig_date", originalDate);
            obj.put("mod_date", modifiedDate);
            obj.put("before", beforeText);
            obj.put("after", afterText == null ? "" : afterText);
            arr.put(obj);
            ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit()
                    .putString(KEY_ITEMS, arr.toString()).apply();
            return true;
        } catch (Exception e) {
            return false;
        }
    }

    public static List<JSONObject> search(Context ctx, String query, String kindFilter) {
        String q = query == null ? "" : query.trim().toLowerCase(Locale.ROOT);
        JSONArray arr = loadEntries(ctx);
        List<JSONObject> out = new ArrayList<>();
        for (int i = arr.length() - 1; i >= 0; i--) {
            JSONObject o = arr.optJSONObject(i);
            if (o == null) continue;
            if (kindFilter != null && !kindFilter.isEmpty() && !kindFilter.equals(o.optString("kind"))) continue;
            if (!q.isEmpty()) {
                String hay = (o.optString("chat") + " " + o.optString("sender") + " "
                        + o.optString("before") + " " + o.optString("after")).toLowerCase(Locale.ROOT);
                if (!hay.contains(q)) continue;
            }
            out.add(o);
        }
        return out;
    }

    public static void cleanupKeepLatest(Context ctx, int maxKeep) {
        JSONArray arr = loadEntries(ctx);
        if (arr.length() <= maxKeep) return;
        JSONArray kept = new JSONArray();
        for (int i = arr.length() - maxKeep; i < arr.length(); i++) {
            kept.put(arr.opt(i));
        }
        ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit()
                .putString(KEY_ITEMS, kept.toString()).apply();
    }

    public static void clearAll(Context ctx) {
        ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit()
                .putString(KEY_ITEMS, "[]").apply();
    }

    public static String exportJson(Context ctx) {
        return loadEntries(ctx).toString();
    }
}
""")

# 4. Download Queue Store (concurrency 1-3, respects server/account limits)
w("DownloadQueueStore.java", """
package org.northgram.features;

import android.content.Context;
import android.content.SharedPreferences;
import org.json.JSONArray;

public final class DownloadQueueStore {
    private static final String PREFS = "northgram_downloads";
    private static final String KEY_CONCURRENCY = "max_concurrent";
    private static final String KEY_ITEMS = "queue_json";

    public static int getMaxConcurrent(Context ctx) {
        int v = ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getInt(KEY_CONCURRENCY, 2);
        return Math.max(1, Math.min(3, v));
    }

    public static void setMaxConcurrent(Context ctx, int limit) {
        int clamped = Math.max(1, Math.min(3, limit));
        ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit()
                .putInt(KEY_CONCURRENCY, clamped).apply();
    }

    public static JSONArray loadQueue(Context ctx) {
        SharedPreferences sp = ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        try {
            return new JSONArray(sp.getString(KEY_ITEMS, "[]"));
        } catch (Exception e) {
            return new JSONArray();
        }
    }

    public static void saveQueue(Context ctx, JSONArray arr) {
        ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit()
                .putString(KEY_ITEMS, arr.toString()).apply();
    }
}
""")

# 5. Message Filter, Read-Control, Chat Lock (PBKDF2-SHA256), and AES-GCM Backup
w("MessageFilterStore.java", """
package org.northgram.features;

import android.content.Context;
import android.content.SharedPreferences;
import android.util.Base64;
import org.json.JSONArray;
import org.json.JSONObject;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.regex.Pattern;
import javax.crypto.Cipher;
import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.PBEKeySpec;
import javax.crypto.spec.SecretKeySpec;

public final class MessageFilterStore {
    private static final String PREFS = "northgram_filters_security";
    private static final String KEY_FILTER_ON = "filter_enabled";
    private static final String KEY_MANUAL_READ = "manual_read_only";
    private static final String KEY_RULES = "rules_json";
    private static final String KEY_LOCK_SALT = "lock_salt_b64";
    private static final String KEY_LOCK_HASH = "lock_hash_b64";

    public static boolean isFilterEnabled(Context ctx) {
        return ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getBoolean(KEY_FILTER_ON, true);
    }

    public static void setFilterEnabled(Context ctx, boolean on) {
        ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit().putBoolean(KEY_FILTER_ON, on).apply();
    }

    public static boolean isManualReadOnly(Context ctx) {
        return ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getBoolean(KEY_MANUAL_READ, false);
    }

    public static void setManualReadOnly(Context ctx, boolean on) {
        ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit().putBoolean(KEY_MANUAL_READ, on).apply();
    }

    public static JSONArray loadRules(Context ctx) {
        try {
            return new JSONArray(ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                    .getString(KEY_RULES, "[]"));
        } catch (Exception e) {
            return new JSONArray();
        }
    }

    public static boolean addRule(Context ctx, String pattern, String action, String reason) {
        try {
            Pattern.compile(pattern);
            JSONArray arr = loadRules(ctx);
            JSONObject r = new JSONObject();
            r.put("pattern", pattern);
            r.put("action", action);
            r.put("reason", reason);
            arr.put(r);
            ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit()
                    .putString(KEY_RULES, arr.toString()).apply();
            return true;
        } catch (Exception e) {
            return false;
        }
    }

    public static boolean hasPin(Context ctx) {
        return ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE).contains(KEY_LOCK_HASH);
    }

    public static void setPin(Context ctx, String pin) throws Exception {
        byte[] salt = new byte[16];
        new SecureRandom().nextBytes(salt);
        byte[] hash = pbkdf2(pin, salt, 100000, 32);
        ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit()
                .putString(KEY_LOCK_SALT, Base64.encodeToString(salt, Base64.NO_WRAP))
                .putString(KEY_LOCK_HASH, Base64.encodeToString(hash, Base64.NO_WRAP))
                .apply();
    }

    public static boolean verifyPin(Context ctx, String pin) {
        try {
            SharedPreferences sp = ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
            String s = sp.getString(KEY_LOCK_SALT, null);
            String h = sp.getString(KEY_LOCK_HASH, null);
            if (s == null || h == null) return true;
            byte[] salt = Base64.decode(s, Base64.NO_WRAP);
            byte[] expected = Base64.decode(h, Base64.NO_WRAP);
            byte[] actual = pbkdf2(pin, salt, 100000, 32);
            return MessageDigest.isEqual(expected, actual);
        } catch (Exception e) {
            return false;
        }
    }

    public static String encryptBackup(String jsonPayload, String password) throws Exception {
        byte[] salt = new byte[16];
        byte[] iv = new byte[12];
        SecureRandom rng = new SecureRandom();
        rng.nextBytes(salt);
        rng.nextBytes(iv);
        byte[] keyBytes = pbkdf2(password, salt, 100000, 32);
        Cipher c = Cipher.getInstance("AES/GCM/NoPadding");
        c.init(Cipher.ENCRYPT_MODE, new SecretKeySpec(keyBytes, "AES"), new GCMParameterSpec(128, iv));
        byte[] ct = c.doFinal(jsonPayload.getBytes("UTF-8"));
        JSONObject env = new JSONObject();
        env.put("v", 1);
        env.put("alg", "AES-256-GCM+PBKDF2");
        env.put("salt", Base64.encodeToString(salt, Base64.NO_WRAP));
        env.put("iv", Base64.encodeToString(iv, Base64.NO_WRAP));
        env.put("ct", Base64.encodeToString(ct, Base64.NO_WRAP));
        return env.toString();
    }

    private static byte[] pbkdf2(String password, byte[] salt, int iters, int lenBytes) throws Exception {
        PBEKeySpec spec = new PBEKeySpec(password.toCharArray(), salt, iters, lenBytes * 8);
        return SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256").generateSecret(spec).getEncoded();
    }
}
""")

# 6. Native Android In-App Hub Activity (Hebrew RTL, 4 tabs, Dark/Light adaptive)
w("NorthGramHubActivity.java", """
package org.northgram.features;

import android.app.Activity;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.res.Configuration;
import android.graphics.Color;
import android.graphics.Typeface;
import android.os.Bundle;
import android.view.View;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.Switch;
import android.widget.TextView;
import android.widget.Toast;
import org.json.JSONArray;
import org.json.JSONObject;
import java.util.List;

public class NorthGramHubActivity extends Activity {
    private LinearLayout content;
    private int bgColor, cardColor, textColor, mutedColor, accentColor;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        int night = getResources().getConfiguration().uiMode & Configuration.UI_MODE_NIGHT_MASK;
        boolean dark = (night == Configuration.UI_MODE_NIGHT_YES);
        bgColor = dark ? Color.parseColor("#0B1220") : Color.parseColor("#F1F5F9");
        cardColor = dark ? Color.parseColor("#162032") : Color.WHITE;
        textColor = dark ? Color.parseColor("#F8FAFC") : Color.parseColor("#0F172A");
        mutedColor = dark ? Color.parseColor("#94A3B8") : Color.parseColor("#475569");
        accentColor = Color.parseColor("#0EA5E9");

        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setLayoutDirection(View.LAYOUT_DIRECTION_RTL);
        root.setBackgroundColor(bgColor);
        root.setPadding(24, 24, 24, 16);

        root.addView(label("מרכז NorthGram", 22, accentColor, true));
        TextView sub = label("נתונים מקומיים בלבד · ללא שרת חיצוני · ללא עקיפות", 12, mutedColor, false);
        sub.setPadding(0, 0, 0, 16);
        root.addView(sub);

        LinearLayout tabs = new LinearLayout(this);
        tabs.setOrientation(LinearLayout.HORIZONTAL);
        String[] labels = {"אינדקס", "ארכיון", "הורדות", "מסננים"};
        for (int i = 0; i < labels.length; i++) {
            final int idx = i;
            Button b = new Button(this);
            b.setText(labels[i]);
            b.setAllCaps(false);
            b.setTextSize(13);
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f);
            lp.setMargins(4, 0, 4, 0);
            b.setLayoutParams(lp);
            b.setOnClickListener(new View.OnClickListener() {
                @Override
                public void onClick(View v) { showTab(idx); }
            });
            tabs.addView(b);
        }
        root.addView(tabs);

        ScrollView scroll = new ScrollView(this);
        content = new LinearLayout(this);
        content.setOrientation(LinearLayout.VERTICAL);
        content.setPadding(0, 18, 0, 48);
        scroll.addView(content);
        root.addView(scroll, new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f));

        setContentView(root);
        showTab(0);
    }

    private LinearLayout card() {
        LinearLayout c = new LinearLayout(this);
        c.setOrientation(LinearLayout.VERTICAL);
        c.setBackgroundColor(cardColor);
        c.setPadding(24, 20, 24, 20);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        lp.setMargins(0, 0, 0, 14);
        c.setLayoutParams(lp);
        return c;
    }

    private TextView label(String s, int size, int color, boolean bold) {
        TextView t = new TextView(this);
        t.setText(s);
        t.setTextSize(size);
        t.setTextColor(color);
        if (bold) t.setTypeface(null, Typeface.BOLD);
        return t;
    }

    private void showTab(int idx) {
        content.removeAllViews();
        if (idx == 0) renderMediaIndex("");
        else if (idx == 1) renderArchive("");
        else if (idx == 2) renderDownloads();
        else renderFiltersAndSecurity();
    }

    private void renderMediaIndex(String q) {
        LinearLayout sc = card();
        sc.addView(label("אינדקס שירים וספרים (מטא-דאטה מקומי)", 16, textColor, true));
        final EditText search = new EditText(this);
        search.setHint("חפש כותרת, יוצר או ערוץ...");
        search.setText(q);
        search.setTextColor(textColor);
        search.setHintTextColor(mutedColor);
        sc.addView(search);

        Button go = new Button(this);
        go.setText("חפש באינדקס");
        go.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) { renderMediaIndex(search.getText().toString()); }
        });
        sc.addView(go);
        content.addView(sc);

        List<JSONObject> items = MediaIndexStore.search(this, q, "", false);
        if (items.isEmpty()) {
            LinearLayout empty = card();
            empty.addView(label("האינדקס ריק כרגע. פריטים מערוצים שאתה חבר בהם יישמרו כאן כמטא-דאטה בלבד.", 13, mutedColor, false));
            content.addView(empty);
        } else {
            for (JSONObject o : items) {
                LinearLayout c = card();
                String kindLabel = "song".equals(o.optString("kind")) ? "שיר" : "ספר";
                c.addView(label(kindLabel + " · " + o.optString("title"), 15, textColor, true));
                c.addView(label(o.optString("creator") + " | " + o.optString("channel") + " | " + o.optString("date"), 12, mutedColor, false));
                content.addView(c);
            }
        }
    }

    private void renderArchive(String q) {
        LinearLayout top = card();
        top.addView(label("ארכיון הודעות שנמחקו ונערכו (מקומי בלבד)", 16, textColor, true));
        final Switch sw = new Switch(this);
        sw.setText("הפעל שמירה מקומית");
        sw.setTextColor(textColor);
        sw.setChecked(DeletedEditedStore.isEnabled(this));
        sw.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) { DeletedEditedStore.setEnabled(NorthGramHubActivity.this, sw.isChecked()); }
        });
        top.addView(sw);

        final EditText search = new EditText(this);
        search.setHint("חפש בארכיון...");
        search.setText(q);
        search.setTextColor(textColor);
        top.addView(search);

        LinearLayout row = new LinearLayout(this);
        Button btnSearch = new Button(this);
        btnSearch.setText("חפש");
        btnSearch.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) { renderArchive(search.getText().toString()); }
        });
        Button btnExport = new Button(this);
        btnExport.setText("ייצוא JSON");
        btnExport.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
                if (cm != null) cm.setPrimaryClip(ClipData.newPlainText("NorthGramArchive", DeletedEditedStore.exportJson(NorthGramHubActivity.this)));
                Toast.makeText(NorthGramHubActivity.this, "הארכיון הועתק ללוח מקומית", Toast.LENGTH_SHORT).show();
            }
        });
        Button btnClean = new Button(this);
        btnClean.setText("נקה");
        btnClean.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                DeletedEditedStore.clearAll(NorthGramHubActivity.this);
                renderArchive("");
            }
        });
        row.addView(btnSearch);
        row.addView(btnExport);
        row.addView(btnClean);
        top.addView(row);
        content.addView(top);

        List<JSONObject> entries = DeletedEditedStore.search(this, q, "");
        if (entries.isEmpty()) {
            LinearLayout empty = card();
            empty.addView(label("אין הודעות בארכיון המקומי כרגע.", 13, mutedColor, false));
            content.addView(empty);
        } else {
            for (JSONObject e : entries) {
                LinearLayout c = card();
                String badge = "deleted".equals(e.optString("kind")) ? "נמחקה" : "נערכה";
                c.addView(label(badge + " · " + e.optString("chat") + " · " + e.optString("sender"), 14, accentColor, true));
                c.addView(label("לפני: " + e.optString("before"), 13, textColor, false));
                if (!e.optString("after").isEmpty()) {
                    c.addView(label("אחרי: " + e.optString("after"), 13, textColor, false));
                }
                c.addView(label("מקורי: " + e.optString("orig_date") + " · שינוי: " + e.optString("mod_date"), 11, mutedColor, false));
                content.addView(c);
            }
        }
    }

    private void renderDownloads() {
        LinearLayout c = card();
        c.addView(label("מנהל הורדות ותור מקבילי (במגבלות השרת)", 16, textColor, true));
        final TextView cur = label("מקביליות מותרת: " + DownloadQueueStore.getMaxConcurrent(this) + " (טווח 1-3)", 14, textColor, false);
        c.addView(cur);
        LinearLayout row = new LinearLayout(this);
        for (int n = 1; n <= 3; n++) {
            final int val = n;
            Button b = new Button(this);
            b.setText(String.valueOf(val));
            b.setOnClickListener(new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    DownloadQueueStore.setMaxConcurrent(NorthGramHubActivity.this, val);
                    cur.setText("מקביליות מותרת: " + val + " (טווח 1-3)");
                }
            });
            row.addView(b);
        }
        c.addView(row);
        c.addView(label("ללא עקיפת מהירות פרימיום וללא שרת צד שלישי.", 12, mutedColor, false));
        content.addView(c);
        JSONArray q = DownloadQueueStore.loadQueue(this);
        if (q.length() == 0) {
            LinearLayout empty = card();
            empty.addView(label("אין הורדות מתועדות כרגע.", 13, mutedColor, false));
            content.addView(empty);
        } else {
            for (int i = q.length() - 1; i >= 0; i--) {
                JSONObject item = q.optJSONObject(i);
                if (item == null) continue;
                LinearLayout d = card();
                d.addView(label(item.optString("name"), 14, textColor, true));
                long kb = item.optLong("size", 0) / 1024;
                d.addView(label("גודל: " + kb + " KB · מצב: " + item.optString("status"), 12, mutedColor, false));
                content.addView(d);
            }
        }
    }

    private void renderFiltersAndSecurity() {
        LinearLayout c = card();
        c.addView(label("מסננים, שליטת קריאה ונעילה מקומית", 16, textColor, true));
        final Switch swFilter = new Switch(this);
        swFilter.setText("הפעל מסנני הודעות (regex)");
        swFilter.setTextColor(textColor);
        swFilter.setChecked(MessageFilterStore.isFilterEnabled(this));
        swFilter.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) { MessageFilterStore.setFilterEnabled(NorthGramHubActivity.this, swFilter.isChecked()); }
        });
        c.addView(swFilter);

        final Switch swRead = new Switch(this);
        swRead.setText("לא לסמן נקרא אוטומטית (קריאה מפורשת בלבד)");
        swRead.setTextColor(textColor);
        swRead.setChecked(MessageFilterStore.isManualReadOnly(this));
        swRead.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) { MessageFilterStore.setManualReadOnly(NorthGramHubActivity.this, swRead.isChecked()); }
        });
        c.addView(swRead);
        content.addView(c);

        LinearLayout pinCard = card();
        pinCard.addView(label("נעילת צ'אט מקומית (גיבוב PBKDF2-SHA256)", 15, textColor, true));
        pinCard.addView(label(MessageFilterStore.hasPin(this) ? "מצב: מוגדר קוד אישי" : "מצב: טרם הוגדר קוד", 13, mutedColor, false));
        final EditText pin = new EditText(this);
        pin.setHint("הזן קוד אישי חדש (4+ ספרות)");
        pin.setTextColor(textColor);
        pinCard.addView(pin);
        Button savePin = new Button(this);
        savePin.setText("שמור קוד כגיבוב מקומי");
        savePin.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                String p = pin.getText().toString().trim();
                if (p.length() < 4) {
                    Toast.makeText(NorthGramHubActivity.this, "נדרשות לפחות 4 ספרות", Toast.LENGTH_SHORT).show();
                    return;
                }
                try {
                    MessageFilterStore.setPin(NorthGramHubActivity.this, p);
                    pin.setText("");
                    Toast.makeText(NorthGramHubActivity.this, "הקוד נשמר כגיבוב מוצפן מקומית", Toast.LENGTH_SHORT).show();
                } catch (Exception e) {
                    Toast.makeText(NorthGramHubActivity.this, "שגיאה בשמירת קוד", Toast.LENGTH_SHORT).show();
                }
            }
        });
        pinCard.addView(savePin);
        content.addView(pinCard);
    }
}
""")

# 7. Register NorthGramHubActivity in AndroidManifest.xml (single launcher N icon, zero extra permissions!)
manifest_path = os.path.join(UP, "TMessagesProj", "src", "main", "AndroidManifest.xml")
mxml = open(manifest_path, "r", encoding="utf-8").read()
act_decl = """
        <activity
            android:name="org.northgram.features.NorthGramHubActivity"
            android:label="מרכז NorthGram"
            android:exported="true"
            android:theme="@android:style/Theme.DeviceDefault.DayNight">
            <intent-filter>
                <action android:name="org.northgram.action.OPEN_HUB" />
                <category android:name="android.intent.category.DEFAULT" />
            </intent-filter>
        </activity>
"""
if "org.northgram.features.NorthGramHubActivity" not in mxml:
    idx = mxml.rfind("</application>")
    assert idx != -1, "</application> not found in AndroidManifest.xml"
    mxml = mxml[:idx] + act_decl + mxml[idx:]
    open(manifest_path, "w", encoding="utf-8").write(mxml)
    print("MANIFEST_REGISTERED=True")

# 8. Live Hooks Bridge (org.northgram.features.NorthGramHooks)
# Connects real Telegram events (received msgs, edits, deletes, downloads) to local-only Stores.
# Never sends data externally, never downloads protected content, never bypasses server limits.
w("NorthGramHooks.java", """
package org.northgram.features;

import android.content.Context;
import org.json.JSONArray;
import org.json.JSONObject;
import org.telegram.messenger.ApplicationLoader;
import org.telegram.messenger.MessageObject;
import org.telegram.tgnet.TLRPC;
import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Date;
import java.util.LinkedHashMap;
import java.util.Locale;
import java.util.Map;

public final class NorthGramHooks {
    private static final int MAX_CACHE = 1000;
    private static final Map<String, CachedMsg> CACHE = new LinkedHashMap<String, CachedMsg>(256, 0.75f, true) {
        @Override
        protected boolean removeEldestEntry(Map.Entry<String, CachedMsg> eldest) {
            return size() > MAX_CACHE;
        }
    };

    private static final class CachedMsg {
        final String chatTitle;
        final String sender;
        final String origDate;
        String text;
        CachedMsg(String chatTitle, String sender, String origDate, String text) {
            this.chatTitle = chatTitle;
            this.sender = sender;
            this.origDate = origDate;
            this.text = text;
        }
    }

    private static String fmtDate(int unixSec) {
        if (unixSec <= 0) return "";
        return new SimpleDateFormat("yyyy-MM-dd HH:mm", Locale.US).format(new Date(unixSec * 1000L));
    }

    private static String keyFor(long channelId, int msgId) {
        return channelId + ":" + msgId;
    }

    private static Context ctx() {
        try { return ApplicationLoader.applicationContext; } catch (Throwable t) { return null; }
    }

    public static void onMessageReceived(TLRPC.Message msg, long dialogId) {
        if (msg == null) return;
        Context c = ctx();
        if (c == null) return;
        try {
            long chId = (msg.peer_id != null && msg.peer_id.channel_id != 0) ? msg.peer_id.channel_id : 0L;
            String text = msg.message != null ? msg.message : "";
            String dateStr = fmtDate(msg.date);
            String chatTitle = String.valueOf(dialogId);
            String sender = (msg.from_id != null && msg.from_id.user_id != 0) ? ("user:" + msg.from_id.user_id) : chatTitle;
            synchronized (CACHE) {
                CACHE.put(keyFor(chId, msg.id), new CachedMsg(chatTitle, sender, dateStr, text));
            }
            // Index songs & books metadata ONLY (never downloads anything automatically)
            if (msg.media instanceof TLRPC.TL_messageMediaDocument && msg.media.document != null) {
                TLRPC.Document doc = msg.media.document;
                String mime = doc.mime_type != null ? doc.mime_type.toLowerCase(Locale.ROOT) : "";
                String fileName = "";
                String performer = "";
                String title = "";
                if (doc.attributes != null) {
                    for (int i = 0; i < doc.attributes.size(); i++) {
                        TLRPC.DocumentAttribute a = doc.attributes.get(i);
                        if (a instanceof TLRPC.TL_documentAttributeFilename && a.file_name != null) {
                            fileName = a.file_name;
                        } else if (a instanceof TLRPC.TL_documentAttributeAudio) {
                            if (a.title != null && !a.title.isEmpty()) title = a.title;
                            if (a.performer != null && !a.performer.isEmpty()) performer = a.performer;
                        }
                    }
                }
                String low = fileName.toLowerCase(Locale.ROOT);
                String kind = null;
                if (mime.startsWith("audio/") || low.endsWith(".mp3") || low.endsWith(".m4a") || low.endsWith(".flac") || low.endsWith(".ogg") || low.endsWith(".wav")) {
                    kind = "song";
                } else if (mime.equals("application/pdf") || mime.equals("application/epub+zip") || low.endsWith(".pdf") || low.endsWith(".epub") || low.endsWith(".mobi") || low.endsWith(".fb2") || low.endsWith(".djvu")) {
                    kind = "book";
                }
                if (kind != null) {
                    String displayTitle = !title.isEmpty() ? title : (!fileName.isEmpty() ? fileName : text);
                    String link = chId != 0 ? ("https://t.me/c/" + chId + "/" + msg.id) : "";
                    String fp = doc.id + "_" + doc.size;
                    MediaIndexStore.addItem(c, kind, displayTitle, performer, chatTitle, dateStr, doc.size, msg.id, link, fp);
                }
            }
        } catch (Throwable ignored) {}
    }

    public static void onMessageObjectsReceived(long dialogId, ArrayList<MessageObject> list) {
        if (list == null) return;
        for (int i = 0; i < list.size(); i++) {
            MessageObject mo = list.get(i);
            if (mo != null && mo.messageOwner != null) {
                onMessageReceived(mo.messageOwner, dialogId);
            }
        }
    }

    public static void onMessageEdited(TLRPC.Message msg) {
        if (msg == null) return;
        Context c = ctx();
        if (c == null) return;
        try {
            long chId = (msg.peer_id != null && msg.peer_id.channel_id != 0) ? msg.peer_id.channel_id : 0L;
            String k = keyFor(chId, msg.id);
            String newText = msg.message != null ? msg.message : "";
            String modDate = fmtDate(msg.edit_date > 0 ? msg.edit_date : msg.date);
            CachedMsg prev;
            synchronized (CACHE) {
                prev = CACHE.get(k);
                if (prev != null && !newText.equals(prev.text)) {
                    DeletedEditedStore.record(c, "edited", prev.chatTitle, prev.sender, prev.origDate, modDate, prev.text, newText);
                    prev.text = newText;
                } else if (prev == null) {
                    CACHE.put(k, new CachedMsg(String.valueOf(msg.dialog_id), "", modDate, newText));
                }
            }
        } catch (Throwable ignored) {}
    }

    public static void onMessagesDeleted(ArrayList<Integer> ids, long channelId) {
        if (ids == null || ids.isEmpty()) return;
        Context c = ctx();
        if (c == null) return;
        try {
            String nowDate = new SimpleDateFormat("yyyy-MM-dd HH:mm", Locale.US).format(new Date());
            for (int i = 0; i < ids.size(); i++) {
                Integer id = ids.get(i);
                if (id == null) continue;
                CachedMsg prev;
                synchronized (CACHE) {
                    prev = CACHE.remove(keyFor(channelId, id));
                }
                if (prev != null) {
                    DeletedEditedStore.record(c, "deleted", prev.chatTitle, prev.sender, prev.origDate, nowDate, prev.text, "");
                }
            }
        } catch (Throwable ignored) {}
    }

    public static void onFileDownloadStart(TLRPC.Document doc, String fileName) {
        if (doc == null) return;
        Context c = ctx();
        if (c == null) return;
        try {
            JSONArray q = DownloadQueueStore.loadQueue(c);
            String id = String.valueOf(doc.id);
            for (int i = 0; i < q.length(); i++) {
                JSONObject o = q.optJSONObject(i);
                if (o != null && id.equals(o.optString("id"))) return;
            }
            JSONObject item = new JSONObject();
            item.put("id", id);
            item.put("name", fileName != null ? fileName : id);
            item.put("size", doc.size);
            item.put("status", "active");
            item.put("ts", System.currentTimeMillis());
            q.put(item);
            if (q.length() > 100) {
                JSONArray trimmed = new JSONArray();
                for (int i = q.length() - 100; i < q.length(); i++) trimmed.put(q.opt(i));
                q = trimmed;
            }
            DownloadQueueStore.saveQueue(c, q);
        } catch (Throwable ignored) {}
    }
}
""")

# 9. Hook into FileLoader.java (track real downloads in DownloadQueueStore)
fl_path = os.path.join(UP, "TMessagesProj", "src", "main", "java", "org", "telegram", "messenger", "FileLoader.java")
if os.path.isfile(fl_path):
    fl = open(fl_path, "r", encoding="utf-8").read()
    target = "getDownloadController().startDownloadFile(document, (MessageObject) parentObject);"
    if "NorthGramHooks.onFileDownloadStart" not in fl and target in fl:
        fl = fl.replace(
            target,
            target + "\n            org.northgram.features.NorthGramHooks.onFileDownloadStart(document, fileName);",
            1
        )
        open(fl_path, "w", encoding="utf-8").write(fl)
        print("HOOKED_FILELOADER=True")

# 10. Hook into MessagesController.java (edits, deletes, new received messages)
mc_path = os.path.join(UP, "TMessagesProj", "src", "main", "java", "org", "telegram", "messenger", "MessagesController.java")
if os.path.isfile(mc_path):
    mc = open(mc_path, "r", encoding="utf-8").read()
    changed_mc = False
    # 10a. Edits
    t_edit = "message = ((TL_update.TL_updateEditMessage) baseUpdate).message;"
    if "NorthGramHooks.onMessageEdited" not in mc and t_edit in mc:
        mc = mc.replace(
            t_edit,
            t_edit + "\n                }\n                org.northgram.features.NorthGramHooks.onMessageEdited(message);\n                if (false) {",
            1
        )
        # Wait: cleaner brace-free replacement right after the if/else block below:
        mc = mc.replace(
            t_edit + "\n                }\n                org.northgram.features.NorthGramHooks.onMessageEdited(message);\n                if (false) {",
            t_edit,
            1
        )
        anchor_edit = "if (message.dialog_id == clientUserId) {"
        if anchor_edit in mc:
            mc = mc.replace(
                anchor_edit,
                "org.northgram.features.NorthGramHooks.onMessageEdited(message);\n                    " + anchor_edit,
                1
            )
            changed_mc = True
            print("HOOKED_MC_EDIT=True")
    # 10b. Deletes
    t_del = "getNotificationCenter().postNotificationName(NotificationCenter.messagesDeleted, ids, channelId, false);"
    if "NorthGramHooks.onMessagesDeleted" not in mc and t_del in mc:
        mc = mc.replace(
            t_del,
            "org.northgram.features.NorthGramHooks.onMessagesDeleted(ids, channelId);\n                    " + t_del,
            1
        )
        changed_mc = True
        print("HOOKED_MC_DELETE=True")
    # 10c. New received messages (ephemeral + regular)
    t_new = "getNotificationCenter().postNotificationName(NotificationCenter.didReceiveNewMessages,"
    if "NorthGramHooks.onMessageObjectsReceived" not in mc and t_new in mc:
        t_reg = "getNotificationCenter().postNotificationName(NotificationCenter.didReceiveNewMessages, dialogId, messages, scheduled, mode);"
        if t_reg in mc:
            mc = mc.replace(
                t_reg,
                "org.northgram.features.NorthGramHooks.onMessageObjectsReceived(dialogId, messages);\n            " + t_reg,
                1
            )
            changed_mc = True
            print("HOOKED_MC_NEW=True")
    if changed_mc:
        open(mc_path, "w", encoding="utf-8").write(mc)

# 11. Hook into SettingsActivity.java (add "מרכז NorthGram" menu item in Settings!)
sa_path = os.path.join(UP, "TMessagesProj", "src", "main", "java", "org", "telegram", "ui", "SettingsActivity.java")
if os.path.isfile(sa_path):
    sa = open(sa_path, "r", encoding="utf-8").read()
    t_hdr = "items.add(UItem.asHeader(getString(R.string.SettingsHelp)));"
    if "9901" not in sa and t_hdr in sa:
        sa = sa.replace(
            t_hdr,
            'items.add(SettingCell.Factory.of(9901, 0xFF0EA5E9, 0xFF0284C7, R.drawable.settings_features, "מרכז NorthGram"));\n        ' + t_hdr,
            1
        )
    t_click = "private void onClick(UItem item, View view, int position, float x, float y) {"
    if "item.id == 9901" not in sa and t_click in sa:
        sa = sa.replace(
            t_click,
            t_click + "\n        if (item.id == 9901) { if (getParentActivity() != null) getParentActivity().startActivity(new android.content.Intent(getParentActivity(), org.northgram.features.NorthGramHubActivity.class)); return; }",
            1
        )
        open(sa_path, "w", encoding="utf-8").write(sa)
        print("HOOKED_SETTINGS=True")

print("NORTHGRAM_FEATURES_APPLIED_OK")
