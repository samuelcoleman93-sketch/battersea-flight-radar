import datetime
import urllib.request
import json
from PIL import Image, ImageDraw, ImageFont

# 1. Canvas setup (Inkplate 10 resolution: 1200 x 825)
W, H = 1200, 825
img = Image.new("L", (W, H), 255)  # 255 = white background
draw = ImageDraw.Draw(img)

# Try to load a clean monospace/sans font, fallback to default if missing
try:
    font_title = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 34)
    font_sub = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 19)
    font_mono = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 21)
    font_mono_sm = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 16)
except Exception:
    font_title = font_sub = font_mono = font_mono_sm = ImageFont.load_default()

# 2. Fetch live flights near Battersea Park (51.479, -0.156) within 25 nm
LAT, LON = 51.479, -0.156
flights = []
try:
    url = f"https://opendata.adsb.fi/api/v2/lat/{LAT}/lon/{LON}/dist/25"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.loads(resp.read().decode())
        for ac in (data.get("ac") or data.get("aircraft") or []):
            callsign = (ac.get("flight") or "").strip()
            alt = ac.get("alt_baro")
            gs = ac.get("gs")
            track = ac.get("track")
            lat = ac.get("lat")
            lon = ac.get("lon")
            ac_type = (ac.get("t") or "---").strip()
            if callsign and isinstance(alt, (int, float)) and lat is not None and lon is not None:
                flights.append({
                    "callsign": callsign,
                    "type": ac_type,
                    "alt": int(alt),
                    "gs": int(gs) if gs else 0,
                    "hdg": int(track) if track is not None else 0,
                    "lat": lat,
                    "lon": lon,
                })
except Exception as e:
    print(f"Fetch warning: {e}")

# Sort lowest altitude first (closest to Heathrow approach)
flights.sort(key=lambda x: x["alt"])

# 3. Left pane: East-Up Blueprint Map Frame
map_x0, map_y0, map_x1, map_y1 = 40, 40, 560, 785
draw.rectangle([map_x0, map_y0, map_x1, map_y1], outline=0, width=3)

# Cardinal directions (East-Up)
draw.text((292, 12), "E", fill=0, font=font_sub)
draw.text((290, 793), "W", fill=0, font=font_sub)
draw.text((14, 402), "N", fill=0, font=font_sub)
draw.text((572, 402), "S", fill=0, font=font_sub)

# Compass rose (top-left of map)
cx, cy = 100, 100
draw.ellipse([cx-24, cy-24, cx+24, cy+24], outline=0, width=2)
draw.line([cx, cy-30, cx, cy+30], fill=0, width=2)
draw.line([cx-30, cy, cx+30, cy], fill=0, width=2)
draw.text((cx-5, cy-48), "E", fill=0, font=font_mono_sm)

# Schematic River Thames (along North/left edge in East-up view)
draw.polygon([(42, 120), (140, 120), (175, 420), (150, 783), (42, 783)], fill=235, outline=0)
draw.text((62, 520), "RIVER", fill=0, font=font_mono_sm)
draw.text((62, 540), "THAMES", fill=0, font=font_mono_sm)

# Battersea Park outline & 1 NM range ring
draw.rounded_rectangle([195, 290, 440, 620], radius=55, outline=0, width=2, fill=245)
draw.ellipse([235, 360, 400, 525], outline=0, width=1)
draw.text((255, 445), "BATTERSEA PARK", fill=0, font=font_mono_sm)
draw.text((310, 338), "1 NM", fill=0, font=font_mono_sm)

# Prince of Wales Drive
draw.line([160, 660, 545, 635], fill=0, width=3)
draw.text((220, 668), "PRINCE OF WALES DRIVE", fill=0, font=font_mono_sm)

# Heathrow Approach dashed corridor
for y in range(60, 760, 22):
    draw.line([430, y, 470, y+10], fill=0, width=2)
draw.text((395, 180), "LHR APP 270°", fill=0, font=font_mono_sm)

# Plot up to 6 aircraft on the map (East-Up projection)
for f in flights[:6]:
    # East is up (+lon = smaller y), North is left (+lat = smaller x)
    dx_lat = f["lat"] - LAT
    dx_lon = f["lon"] - LON
    px = int(310 - dx_lat * 1600)
    py = int(440 - dx_lon * 1100)
    if map_x0 + 25 < px < map_x1 - 25 and map_y0 + 25 < py < map_y1 - 25:
        draw.ellipse([px-7, py-7, px+7, py+7], fill=0)
        draw.text((px+10, py-10), f["callsign"], fill=0, font=font_mono_sm)

# 4. Right pane: Live Flight Manifest
rx = 625
now_utc = datetime.datetime.utcnow().strftime("%H:%M:%S")
draw.text((rx, 130), "SW11 BATTERSEA PARK", fill=0, font=font_title)
draw.text((rx, 180), "LIVE FLIGHT RADAR", fill=0, font=font_sub)
draw.text((rx, 220), f"EAST-UP VIEW  •  UTC {now_utc}", fill=0, font=font_mono_sm)
draw.line([rx, 260, 1140, 260], fill=0, width=2)

y = 305
if not flights:
    draw.text((rx, y), "NO AIRCRAFT IN SECTOR", fill=0, font=font_mono)
else:
    for f in flights[:5]:
        fl = f"FL{f['alt']//100:03d}"
        draw.text((rx, y), f"✈  {f['callsign']:<8} | {f['type']:<5}", fill=0, font=font_mono)
        draw.text((rx+38, y+30), f"{fl}  |  {f['gs']:>3} KTS  |  HDG {f['hdg']:03d}°", fill=0, font=font_mono_sm)
        draw.line([rx, y+68, 1140, y+68], fill=180, width=1)
        y += 95

# 5. Save monochrome PNG for Inkplate 10
img.save("radar.png")
print(f"Saved radar.png with {len(flights)} flights.")
