#!/usr/bin/env python3
"""NorthGram branding: distinct package id + launcher icon (no paper plane)."""
import os, re, sys
from PIL import Image, ImageDraw

UP = sys.argv[1] if len(sys.argv) > 1 else "upstream"
SS = 4  # supersample

def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))

def background(size):
    s = size * SS
    top, bot = (6, 24, 48), (8, 74, 92)  # deep navy -> deep teal
    grad = Image.new("RGBA", (1, 256))
    for y in range(256):
        grad.putpixel((0, y), lerp(top, bot, y / 255) + (255,))
    img = grad.resize((s, s))
    d = ImageDraw.Draw(img)
    for fx, fy, r in [(0.14,0.16,0.008),(0.86,0.62,0.007),(0.18,0.84,0.006),(0.66,0.10,0.006),(0.90,0.34,0.005)]:
        cx, cy, rr = fx*s, fy*s, max(r*s, 1)
        d.ellipse([cx-rr, cy-rr, cx+rr, cy+rr], fill=(180, 225, 255, 160))
    m = 0.13 * s
    d.ellipse([m, m, s-m, s-m], outline=(45, 212, 191, 110), width=max(int(0.012*s),1))
    return img

def draw_mark(img, scale=1.0, cx=0.5, cy=0.52):
    """Bold amber N + white north star, centred at (cx,cy) of img."""
    s = img.width
    d = ImageDraw.Draw(img)
    w, h = 0.46*s*scale, 0.50*s*scale
    x0, y0 = cx*s - w/2, cy*s - h/2
    x1, y1 = x0 + w, y0 + h
    stem = 0.30 * w
    amber, light = (255, 165, 31, 255), (255, 197, 61, 255)
    # diagonal first, then stems
    d.polygon([(x0, y0), (x0+stem, y0), (x1, y1), (x1-stem, y1)], fill=light)
    d.rectangle([x0, y0, x0+stem, y1], fill=amber)
    d.rectangle([x1-stem, y0, x1, y1], fill=amber)
    # north star, top-right
    sx, sy, r = cx*s + 0.34*s*scale, cy*s - 0.34*s*scale, 0.085*s*scale
    d.polygon([(sx, sy-r), (sx+r*0.22, sy-r*0.22), (sx+r, sy), (sx+r*0.22, sy+r*0.22),
               (sx, sy+r), (sx-r*0.22, sy+r*0.22), (sx-r, sy), (sx-r*0.22, sy-r*0.22)],
              fill=(255, 255, 255, 255))
    cr = r*0.20
    d.ellipse([sx-cr, sy-cr, sx+cr, sy+cr], fill=(45, 212, 191, 255))
    return img

def full_icon(size, round_icon=False):
    img = draw_mark(background(size))
    img = img.resize((size, size), Image.LANCZOS)
    if round_icon:
        mask = Image.new("L", (size*SS, size*SS), 0)
        ImageDraw.Draw(mask).ellipse([0, 0, size*SS, size*SS], fill=255)
        img.putalpha(mask.resize((size, size), Image.LANCZOS))
    return img

def foreground(size):
    img = Image.new("RGBA", (size*SS, size*SS), (0, 0, 0, 0))
    draw_mark(img, scale=0.82, cy=0.50)
    return img.resize((size, size), Image.LANCZOS)

def bg_only(size):
    return background(size).resize((size, size), Image.LANCZOS)

# 1) distinct applicationId (installs beside Telegram, never over it)
gp = os.path.join(UP, "gradle.properties")
txt = open(gp).read()
new, n = re.subn(r"(?m)^APP_PACKAGE=.*$", "APP_PACKAGE=org.northgram.messenger", txt)
assert n == 1, "APP_PACKAGE not found exactly once"
open(gp, "w").write(new)
print("APP_PACKAGE=org.northgram.messenger")

# 2) every launcher / foreground / background raster, all densities
count = 0
for root, _dirs, files in os.walk(UP):
    if os.sep + "res" + os.sep not in root + os.sep:
        continue
    for f in files:
        low = f.lower()
        if not (low.endswith(".png") or low.endswith(".webp")):
            continue
        if not any(k in low for k in ("launcher", "foreground", "icon_background")):
            continue
        path = os.path.join(root, f)
        with Image.open(path) as old:
            size = old.width
        if "foreground" in low:
            img = foreground(size)
        elif "background" in low:
            img = bg_only(size)
        else:
            img = full_icon(size, round_icon="_round" in low)
        img.save(path)
        count += 1
print(f"icon rasters replaced: {count}")
assert count >= 40, count

# 3) adaptive-icon background + monochrome (themed icon) drawables
BG_XML = '''<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle">
    <gradient android:angle="270" android:startColor="#084A5C" android:endColor="#061830" android:type="linear" />
</shape>
'''
MONO_XML = '''<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="90dp" android:height="90dp"
    android:viewportWidth="90" android:viewportHeight="90">
  <path android:fillColor="#FFFFFF"
      android:pathData="M24,66 L24,24 L33,24 L57,57 L57,24 L66,24 L66,66 L57,66 L33,33 L33,66 Z" />
  <path android:fillColor="#FFFFFF"
      android:pathData="M72,10 L74.5,19.5 L84,22 L74.5,24.5 L72,34 L69.5,24.5 L60,22 L69.5,19.5 Z" />
</vector>
'''
xml_count = 0
for root, _dirs, files in os.walk(UP):
    if os.path.basename(root) != "drawable":
        continue
    for f in files:
        path = os.path.join(root, f)
        if f == "icon_plane.xml":
            open(path, "w").write(MONO_XML); xml_count += 1
        elif "icon" in f and "background" in f and f.endswith(".xml"):
            open(path, "w").write(BG_XML); xml_count += 1
print(f"adaptive/monochrome drawables replaced: {xml_count}")
assert xml_count >= 5, xml_count

# 4) google-services.json must name the new package or processGoogleServices fails
gs = 0
for root, _dirs, files in os.walk(UP):
    if "google-services.json" in files:
        path = os.path.join(root, "google-services.json")
        txt = open(path).read()
        if "org.telegram.messenger" in txt:
            open(path, "w").write(txt.replace("org.telegram.messenger", "org.northgram.messenger"))
            gs += 1
print(f"google-services.json updated: {gs}")
assert gs >= 1
print("NorthGram branding applied")
