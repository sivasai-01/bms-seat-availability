#!/usr/bin/env python3
"""BookMyShow monitor with a read-only seat-layout endpoint decoder."""
from __future__ import annotations
import base64, html, json, os, re, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse
from urllib.request import Request, urlopen

import payload as config

STATE_PATH = Path(__file__).with_name("state.json")
STATE_VERSION = 2
IST = timezone(timedelta(hours=5, minutes=30))

def now(): return datetime.now(IST).isoformat(timespec="seconds")

def clean(s): return re.sub(r"\s+", " ", html.unescape(s or "")).strip()
def extract_available_seats(page):
    """Read labels only from elements whose own markup signals an available seat."""
    found=set()
    element=re.compile(r"<([a-z][\w:-]*)\b([^<>]*)>(.*?)</\1\s*>",re.I|re.S)
    seat_pattern=re.compile(r"\b([A-Z]{1,2})[- ]?(?:SEAT\s*)?(\d{1,2})\b",re.I)
    for match in element.finditer(page):
        attrs,inside=match.group(2),match.group(3)
        metadata=html.unescape(attrs+" "+inside[:1000]).lower()
        if not re.search(r"available|bookable|\bfree\b|\bopen\b",metadata): continue
        if re.search(r"unavailable|not.available|occupied|blocked|booked|sold.out",metadata): continue
        label=" ".join((attrs,re.sub(r"<[^>]*>"," ",inside)))
        found.update(f"{row.upper()}{number}" for row,number in seat_pattern.findall(clean(label)))
    # Some compact seat maps render the row and availability in data attributes.
    for attrs in re.findall(r"<[^>]+(?:data-seat|aria-label)[^>]*>",page,re.I):
        meta=html.unescape(attrs).lower()
        if re.search(r"unavailable|occupied|blocked|booked|sold.out",meta) or not re.search(r"available|bookable|\bfree\b|\bopen\b",meta): continue
        found.update(f"{row.upper()}{number}" for row,number in seat_pattern.findall(attrs))
    return sorted(found)

def bms_layout_ref(url):
    """Get the public venue/session identifiers from a BMS seat-layout URL."""
    parsed=urlparse(url)
    parts=[p for p in parsed.path.split("/") if p]
    for i,part in enumerate(parts):
        if part.lower()=="seat-layout" and len(parts)>=i+4:
            return {"event":parts[i+1],"venue":parts[i+2],"session":parts[i+3],"date":parts[i+4] if len(parts)>i+4 else ""}
    query=parse_qs(parsed.query)
    venue=(query.get("cid") or query.get("venueCode") or [None])[0]
    session=(query.get("sid") or query.get("sessionId") or [None])[0]
    if venue and session: return {"event":"","venue":venue,"session":session,"date":""}
    return None

def parse_bms_seat_layout(url, watch):
    ref=bms_layout_ref(url)
    if not ref: raise ValueError("Seat-layout URL needs BMS venue/session identifiers")
    fields={"strCommand":"GETSEATLAYOUT","strAppCode":"WEB","strVenueCode":ref["venue"],"lngTransactionIdentifier":"0","strParam1":ref["session"],"strParam2":"WEB","strParam3":"","strParam4":"","strParam5":"Y","strParam6":"","strParam7":"","strParam8":"","strParam9":"","strParam10":"","strFormat":"json"}
    endpoint="https://services-in.bookmyshow.com/doTrans.aspx"
    req=Request(endpoint,data=urlencode(fields).encode("ascii"),headers={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/130 Safari/537.36","Referer":url,"Origin":"https://in.bookmyshow.com","Content-Type":"application/x-www-form-urlencoded; charset=UTF-8","Accept":"application/json, text/plain, */*"},method="POST")
    with urlopen(req,timeout=20) as response: payload=json.loads(response.read(2_000_000).decode("utf-8","replace"))
    bms=payload.get("BookMyShow",{})
    if str(bms.get("blnSuccess","")).lower()!="true": raise RuntimeError("BMS seat-layout request failed: "+str(bms.get("strException") or bms.get("intException") or "unknown response"))
    try:
        from cryptography.hazmat.primitives import padding
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    except ImportError as exc: raise RuntimeError("Install the dependency with: python -m pip install -r requirements.txt") from exc
    key="kYp3s6v9y$B&E)H+MbQeThWmZq4t7w!z".encode("utf-8")
    key=key.ljust(32,b"\0")[:32]
    cipher=Cipher(algorithms.AES(key),modes.CBC(bytes(16))).decryptor()
    padded=cipher.update(base64.b64decode(bms["strData"]))+cipher.finalize()
    unpadder=padding.PKCS7(128).unpadder()
    decoded=(unpadder.update(padded)+unpadder.finalize()).decode("utf-8")
    if "||" not in decoded: raise ValueError("Unrecognized BMS seat-layout data")
    _,rows_text=decoded.split("||",1)
    seats=[]; row_inventory={}
    for row_blob in rows_text.split("|"):
        cols=row_blob.split(":")
        if len(cols)<3: continue
        row=cols[1].strip().upper()
        if not row or row=="-": continue
        row_inventory[row]=[]
        for item in cols[2:]:
            pieces=item.split("+"); code=pieces[0]
            if len(code)<2: continue
            status=code[1]
            number=pieces[1] if len(pieces)>1 else code[2:]
            if not number.isdigit(): continue
            if int(number)==0:
                row_inventory[row].append({"seat":None,"available":False,"status":status})
                continue
            seat=f"{row}{int(number)}"
            is_available=status in ("1","4")
            row_inventory[row].append({"seat":seat,"available":is_available,"status":status})
            if is_available: seats.append(seat)
    # WATCHES entries use flat keys (showtime, screen, date); merge them with
    # the optional nested filters form so direct seat-layout checks keep labels.
    filters=watch_filters(watch)
    date_text=""
    if ref.get("date"):
        try:
            d=datetime.strptime(ref["date"],"%Y%m%d")
            date_text=f"{d.strftime('%d %b')} {d.strftime('%d %B %Y')} {d.strftime('%Y-%m-%d')}"
        except ValueError: date_text=ref["date"]
    searchable=" ".join([watch.get("movie",""),watch.get("theatre",""),watch.get("screen",""),str(filters.get("screen", "")),ref.get("event",""),ref.get("venue",""),ref.get("session",""),date_text])
    title=watch.get("movie") or ("BookMyShow seat map "+ref.get("event",""))
    return {"title":title,"page_text":searchable,"sold_out":not seats,"available":bool(seats),"times":[filters["showtime"]] if filters.get("showtime") else [],"seats":sorted(set(seats)),"seat_rows":row_inventory,"seat_inventory_verified":True,"checked_at":now(),"bms_event":ref.get("event"),"bms_venue":ref["venue"],"bms_session":ref["session"]}

def parse_page(url, watch=None):
    # Seat-layout links expose a read-only BMS seat map API. Use it instead of
    # scraping the canvas: the canvas itself has no per-seat HTML elements.
    ref=bms_layout_ref(url)
    if ref:
        return parse_bms_seat_layout(url,watch or {})
    req = Request(url, headers={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/125 Safari/537.36", "Accept-Language":"en-IN,en;q=0.9"})
    with urlopen(req, timeout=20) as response:
        page = response.read(4_000_000).decode("utf-8", "replace")
    title_m = re.search(r"<title[^>]*>(.*?)</title", page, re.I|re.S)
    title = clean(re.sub(r"<[^>]+>", " ", title_m.group(1))) if title_m else "BookMyShow listing"
    # Prefer structured page data, then visible text. This deliberately avoids treating
    # arbitrary script bundles as seat inventory.
    text = clean(re.sub(r"<(script|style|noscript)\b[^>]*>.*?</\1>", " ", page, flags=re.I|re.S))
    combined = (title + " " + text).lower()
    sold = any(x in combined for x in ("sold out", "almost full", "currently unavailable", "housefull"))
    available = any(x in combined for x in ("book tickets", "book now", "available seats", "select seats"))
    times = sorted(set(re.findall(r"(?<!\d)(?:0?[1-9]|1[0-2])(?::[0-5]\d)?\s?(?:am|pm)\b", text, re.I)))
    # Seat labels are included only when their element marks them as available.
    seats = extract_available_seats(page)
    return {"title":title, "page_text":text[:120000], "sold_out":sold, "available":available, "times":times, "seats":seats, "seat_inventory_verified":bool(seats), "checked_at":now()}

def watch_filters(w):
    return {**w.get("filters", {}), **{k: w[k] for k in ("screen", "date", "showtime", "row", "seat_range", "min_consecutive") if k in w}}

def row_matches(row, selector):
    row = str(row).upper()
    selectors = selector if isinstance(selector, (list, tuple, set)) else re.split(r"[,;\s]+", str(selector or ""))
    def order(label):
        value = 0
        for char in str(label).upper():
            if not "A" <= char <= "Z":
                return None
            value = value * 26 + ord(char) - ord("A") + 1
        return value
    row_order = order(row)
    for item in selectors:
        token = str(item).strip().upper()
        if not token:
            continue
        if "-" not in token:
            if row == token:
                return True
            continue
        start, end = (part.strip() for part in token.split("-", 1))
        start_order, end_order = order(start), order(end)
        if row_order is not None and start_order is not None and end_order is not None:
            if min(start_order, end_order) <= row_order <= max(start_order, end_order):
                return True
    return False

def qualifying_seats(w, snapshot, seats_override=None):
    filters = watch_filters(w)
    seats = list(seats_override if seats_override is not None else snapshot.get("seats", []))
    apply_filters = bool(w.get("filters_enabled", True))
    if apply_filters and filters.get("row"):
        seats = [s for s in seats if (m := re.fullmatch(r"([A-Z]+)\d+", s)) and row_matches(m.group(1), filters["row"])]
    if apply_filters and filters.get("seat_range"):
        try:
            lo, hi = [int(x) for x in re.split(r"[-:]", str(filters["seat_range"]), 1)]
            seats = [s for s in seats if (m := re.search(r"\d+$", s)) and lo <= int(m.group()) <= hi]
        except Exception:
            return []
    minimum = int(filters.get("min_consecutive", 1) or 1) if apply_filters else 1
    if minimum <= 1:
        return seats
    inventory = snapshot.get("seat_rows")
    if inventory:
        valid = set()
        chosen_row = filters.get("row", "")
        for row, items in inventory.items():
            if chosen_row and not row_matches(row, chosen_row):
                continue
            run = []
            for item in items:
                seat = item.get("seat")
                if seat and item.get("available") and seat in seats:
                    run.append(seat)
                else:
                    if len(run) >= minimum:
                        valid.update(run)
                    run = []
            if len(run) >= minimum:
                valid.update(run)
        return sorted(valid)
    by_row = {}
    for seat in seats:
        m = re.match(r"([A-Z]+)(\d+)$", seat)
        if m:
            by_row.setdefault(m.group(1), set()).add(int(m.group(2)))
    valid = []
    for row, numbers in by_row.items():
        for n in numbers:
            if all(n + i in numbers for i in range(minimum)):
                valid.extend(row + str(n + i) for i in range(minimum))
    return sorted(set(valid))

def matches(w, snapshot):
    filters = watch_filters(w)
    searchable = (snapshot.get("title", "") + " " + snapshot.get("page_text", "")).lower()
    if filters.get("screen") and filters["screen"].lower() not in searchable:
        return False
    if filters.get("date") and filters["date"].lower() not in searchable:
        return False
    if filters.get("showtime") and not any(filters["showtime"].lower() in t.lower() for t in snapshot.get("times", [])):
        return False
    if not snapshot.get("available"):
        return False
    seat_constraints = bool(w.get("filters_enabled", True)) and (filters.get("row") or filters.get("seat_range") or int(filters.get("min_consecutive", 1) or 1) > 1)
    return bool(qualifying_seats(w, snapshot)) if seat_constraints else True

def compact_seats(seats):
    by_row = {}
    for seat in seats:
        m = re.fullmatch(r"([A-Z]+)(\d+)", seat)
        if m:
            by_row.setdefault(m.group(1), set()).add(int(m.group(2)))
    parts = []
    for row, numbers in sorted(by_row.items()):
        values = sorted(numbers)
        i = 0
        while i < len(values):
            start = previous = values[i]
            i += 1
            while i < len(values) and values[i] == previous + 1:
                previous = values[i]
                i += 1
            parts.append(f"{row}{start}-{previous}" if previous > start else f"{row}{start}")
    return parts

def notify(w, snap, seats):
    filters = watch_filters(w)
    movie = w.get("movie") or snap.get("title") or "BookMyShow"
    theatre = w.get("theatre") or "Not specified"
    screen = w.get("screen") or filters.get("screen") or "Not specified"
    date = filters.get("date") or "Not specified"
    showtime = filters.get("showtime") or (snap.get("times") or ["Not specified"])[0]
    checked_at = snap.get("checked_at") or now()
    try:
        checked_at = datetime.fromisoformat(checked_at).astimezone(IST).strftime("%d %b %Y, %I:%M:%S %p IST")
    except (TypeError, ValueError):
        checked_at = str(checked_at)
    seat_text = ", ".join(compact_seats(seats)) if seats else "Available (seat numbers not exposed)"
    message = (f"🎟️ Tickets available\n\n🎬 Movie: {movie}\n📍Theatre: {theatre}\n"
               f"🖥️ Screen: {screen}\n📅 Date: {date}\n🕒 Showtime: {showtime} IST\n"
               f"💺 Available seats: {seat_text}\n⏳ Checked: {checked_at}\n\n"
               "Open the exact BookMyShow link below.")
    data = {"topic": config.NTFY_TOPIC, "title": f"🎬 {movie}", "message": message,
            "priority": 4, "click": w["url"]}
    req = Request(config.NTFY_SERVER.rstrip("/") + "/", data=json.dumps(data, ensure_ascii=False).encode("utf-8"),
                  headers={"Content-Type": "application/json; charset=utf-8"}, method="POST")
    with urlopen(req, timeout=15) as response:
        if response.status != 200:
            raise RuntimeError(f"ntfy returned HTTP {response.status}")

def load_state():
    if not STATE_PATH.exists():
        return {"version": STATE_VERSION, "watches": {}}
    with STATE_PATH.open(encoding="utf-8") as state_file:
        data = json.load(state_file)
    if not isinstance(data, dict) or not isinstance(data.get("watches"), dict):
        raise ValueError("state.json must contain an object with a 'watches' object")
    saved_version = int(data.get("version", 1))
    if saved_version > STATE_VERSION:
        raise ValueError(f"state.json version {saved_version} is newer than this checker supports")
    if saved_version < STATE_VERSION:
        # Version 1 recorded a silent baseline. Reset it once so this version's
        # first check can alert for seats that are already available.
        return {"version": STATE_VERSION, "watches": {}}
    data["version"] = STATE_VERSION
    return data

def save_state(state):
    temporary = STATE_PATH.with_suffix(".json.tmp")
    with temporary.open("w", encoding="utf-8") as state_file:
        json.dump(state, state_file, ensure_ascii=False, indent=2)
        state_file.write("\n")
    temporary.replace(STATE_PATH)

def run_watch(w, state):
    result = {"movie": w.get("movie", ""), "url": w.get("url", ""), "status": "Check failed", "checked_at": now()}
    try:
        snap = parse_page(w["url"], w)
        result["checked_at"] = snap.get("checked_at", now())
        result["available_seats"] = len(snap.get("seats", []))
        result["match"] = matches(w, snap)
        current_seats = sorted(set(snap.get("seats", [])))
        old = state["watches"].get(w["url"])
        old_seats = set(old.get("available_seats", [])) if old else set()
        new_seats = set(current_seats) - old_seats
        if result["match"] and new_seats:
            matching_now = set(qualifying_seats(w, snap))
            alert_seats = sorted(new_seats & matching_now)
            if alert_seats:
                notify(w, snap, alert_seats)
                result["status"] = "New seats; ntfy sent"
                result["seats"] = compact_seats(alert_seats)
            else:
                result["status"] = "Checked; no new matching seats"
        elif result["match"]:
            result["status"] = "Available; no newly opened seats"
        else:
            result["status"] = "Checked; no match"
        # Persist the latest successfully fetched map, including sold-out maps.
        # If ntfy fails above, leave the old snapshot so the next run retries.
        state["watches"][w["url"]] = {"available_seats": current_seats}
    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
    return result

if __name__ == "__main__":
    if not config.NTFY_TOPIC or config.NTFY_TOPIC.startswith("replace-"):
        raise SystemExit("Set NTFY_TOPIC in payload.py before running.")
    if not config.WATCHES:
        raise SystemExit("Add at least one show to WATCHES in payload.py.")
    try:
        state = load_state()
    except Exception as exc:
        raise SystemExit(f"Could not read state.json: {type(exc).__name__}: {exc}") from exc
    configured_urls = {watch["url"] for watch in config.WATCHES}
    state["watches"] = {url: value for url, value in state["watches"].items() if url in configured_urls}
    results = [run_watch(watch, state) for watch in config.WATCHES]
    try:
        save_state(state)
    except Exception as exc:
        raise SystemExit(f"Could not save state.json: {type(exc).__name__}: {exc}") from exc
    ok = all("error" not in result for result in results)
    print(json.dumps({"ok": ok, "checked": len(results), "results": results}, ensure_ascii=False, indent=2))
    if not ok:
        sys.exit(1)
