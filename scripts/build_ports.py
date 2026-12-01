"""
Builds data/ports.json strictly from:
  - datasets/un_locode.csv (UN/LOCODE code list, function code '1' = seaport)
  - datasets/world_port_index/WPI.dbf (NGA World Port Index)

Usage:
  python scripts/build_ports.py
"""

import csv
import json
import os
import random
import re
import struct
from collections import Counter
from typing import Any, Dict, List, Optional, Tuple

UN_LOCODE_PATH = os.path.join("datasets", "un_locode.csv")
WPI_DBF_PATH = os.path.join("datasets", "world_port_index", "WPI.dbf")
OUT_PATH = os.path.join("data", "ports.json")

TOP_CONTAINER_PORTS = {
    "CNSHA", "SGSIN", "CNNGB", "CNSZX", "CNTAO", "CNTXG", "CNXMN", "CNDLC",
    "KRPUS", "HKHKG", "TWKHH", "NLRTM", "BEANR", "DEHAM", "DEBRV", "GBFXT",
    "FRLEH", "ESVLC", "ESALG", "ESBCN", "ITGOA", "GRPIR", "AEJEA", "AEAUH",
    "SAJED", "OMSLL", "INNSA", "INMUN", "INMAA", "INCOK", "LKCMB", "EGPSD",
    "MATNG", "ZADUR", "ZACPT", "USLAX", "USLGB", "USNYC", "USSAV", "USHOU",
    "CAVAN", "PAMIT", "PABLB", "BRSSZ", "JPTYO", "JPYOK", "JPOSA", "AUSYD",
    "AUMEL", "MYPKG", "MYTPP", "THLCH", "IDTPP", "VNSGN", "PHMNL",
}

HARBOR_TYPE_MAP = {
    "CN": "Coastal (Natural)",
    "CB": "Coastal (Breakwater)",
    "CT": "Coastal (Tide Gate)",
    "RN": "River (Natural)",
    "RB": "River (Basin)",
    "RT": "River (Tide Gate)",
    "LC": "Lake or Canal",
    "OR": "Open Roadstead",
    "TH": "Typhoon Harbor",
}

_COORD_RE = re.compile(r"^(\d{2})(\d{2})([NS])\s+(\d{3})(\d{2})([EW])$")


def parse_unlocode_coords(raw: str) -> Optional[Tuple[float, float]]:
    """Converts UN/LOCODE coordinate string (e.g. '5106N 00428E') to decimal (lat, lng)."""
    if not raw:
        return None
    m = _COORD_RE.match(raw.strip().upper())
    if not m:
        return None
    lat_deg, lat_min, lat_h, lng_deg, lng_min, lng_h = m.groups()
    lat = int(lat_deg) + int(lat_min) / 60.0
    lng = int(lng_deg) + int(lng_min) / 60.0
    if lat_h == "S":
        lat = -lat
    if lng_h == "W":
        lng = -lng
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lng <= 180.0):
        return None
    return round(lat, 6), round(lng, 6)


def normalize_name(name: str) -> str:
    """Normalizes port names for matching between UN/LOCODE and NGA WPI."""
    s = re.sub(r"\([^)]*\)", "", name.upper())
    s = re.sub(r"^(PORT OF|PUERTO DE|PORTO DI|PORT DE)\s+", "", s.strip())
    s = re.sub(r"[^A-Z0-9]", "", s)
    return s


def match_wpi(
    cc: str,
    norm: str,
    wpi_index: Dict[Tuple[str, str], Dict[str, Any]],
    wpi_by_cc: Dict[str, List[Tuple[str, Dict[str, Any]]]],
) -> Optional[Dict[str, Any]]:
    """Matches UN/LOCODE port to NGA WPI by exact normalized name, then substring within country."""
    exact = wpi_index.get((cc, norm))
    if exact:
        return exact
    if len(norm) >= 5:
        for w_norm, w_val in wpi_by_cc.get(cc, []):
            if norm in w_norm or w_norm in norm:
                return w_val
    return None


def read_nga_wpi(dbf_path: str) -> Dict[Tuple[str, str], Dict[str, Any]]:
    """Reads NGA World Port Index DBF records keyed by (country_code, normalized_name)."""
    if not os.path.exists(dbf_path):
        raise FileNotFoundError(f"Missing NGA WPI file: {dbf_path}")

    wanted = {"PORT_NAME", "COUNTRY", "LATITUDE", "LONGITUDE", "HARBORSIZE", "HARBORTYPE"}
    wpi_index: Dict[Tuple[str, str], Dict[str, Any]] = {}

    with open(dbf_path, "rb") as f:
        header = f.read(32)
        num_records, header_len, rec_len = struct.unpack("<IHH", header[4:12])
        fields = []
        while True:
            fld = f.read(32)
            if not fld or fld[0] == 0x0D:
                break
            name = fld[:11].split(b"\x00")[0].decode("ascii", errors="ignore")
            fields.append((name, fld[16]))

        offsets: Dict[str, Tuple[int, int]] = {}
        off = 1
        for fname, flen in fields:
            if fname in wanted:
                offsets[fname] = (off, flen)
            off += flen

        f.seek(header_len)
        for _ in range(num_records):
            rec = f.read(rec_len)
            if not rec or rec[0] == 0x2A:
                continue

            row = {}
            for k, (f_off, f_len) in offsets.items():
                row[k] = rec[f_off : f_off + f_len].decode("utf-8", errors="ignore").strip()

            try:
                lat = float(row.get("LATITUDE", ""))
                lng = float(row.get("LONGITUDE", ""))
            except ValueError:
                continue

            if not (-90.0 <= lat <= 90.0 and -180.0 <= lng <= 180.0):
                continue

            cc = row.get("COUNTRY", "").upper()
            pname = row.get("PORT_NAME", "")
            norm = normalize_name(pname)
            if cc and norm:
                wpi_index[(cc, norm)] = {
                    "name": pname.title(),
                    "lat": round(lat, 6),
                    "lng": round(lng, 6),
                    "harbor_size": row.get("HARBORSIZE", ""),
                    "harbor_type": HARBOR_TYPE_MAP.get(row.get("HARBORTYPE", ""), "Seaport"),
                }
    return wpi_index


def build_ports() -> None:
    if not os.path.exists(UN_LOCODE_PATH):
        raise FileNotFoundError(f"Missing UN/LOCODE file: {UN_LOCODE_PATH}")

    wpi_index = read_nga_wpi(WPI_DBF_PATH)
    wpi_by_cc: Dict[str, List[Tuple[str, Dict[str, Any]]]] = {}
    for (w_cc, w_norm), w_val in wpi_index.items():
        wpi_by_cc.setdefault(w_cc, []).append((w_norm, w_val))

    ports: List[Dict[str, Any]] = []
    seen_codes = set()
    dropped_no_coords = 0
    matched_wpi = 0

    with open(UN_LOCODE_PATH, "r", encoding="utf-8", errors="replace", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            func = (row.get("Function") or "").strip()
            cc = (row.get("Country") or "").strip().upper()
            loc = (row.get("Location") or "").strip().upper()
            unlocode = f"{cc}{loc}"
            # Keep function code '1' seaports (and top container hubs like CNSHA if listed without '1')
            if "1" not in func and unlocode not in TOP_CONTAINER_PORTS:
                continue

            if not cc or not loc or len(cc) != 2 or len(loc) != 3:
                continue

            if unlocode in seen_codes:
                continue

            raw_name = (row.get("NameWoDiacritics") or row.get("Name") or "").strip()
            if not raw_name:
                continue

            norm = normalize_name(raw_name)
            wpi = match_wpi(cc, norm, wpi_index, wpi_by_cc)

            if wpi:
                lat, lng = wpi["lat"], wpi["lng"]
                port_type = wpi["harbor_type"]
                hsize = wpi["harbor_size"]
                matched_wpi += 1
            else:
                coords = parse_unlocode_coords(row.get("Coordinates") or "")
                if coords is None:
                    dropped_no_coords += 1
                    continue
                lat, lng = coords
                port_type = "Seaport"
                hsize = ""

            is_main = (hsize == "L") or (unlocode in TOP_CONTAINER_PORTS)
            tier = "Large" if is_main else ("Medium" if hsize == "M" else "Small")

            seen_codes.add(unlocode)
            ports.append({
                "id": f"{cc}-{loc}",
                "unlocode": unlocode,
                "name": raw_name,
                "city": raw_name,
                "country": cc,
                "lat": lat,
                "lng": lng,
                "type": port_type,
                "tier": tier,
                "isMainPort": is_main,
            })

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(ports, f, indent=2)

    top_countries = Counter(p["country"] for p in ports).most_common(10)
    main_count = sum(1 for p in ports if p["isMainPort"])
    med_count = sum(1 for p in ports if p["tier"] == "Medium")

    print(f"Total seaports written: {len(ports)}")
    print(f"  Matched with NGA WPI (preferred coords): {matched_wpi}")
    print(f"  Main ports (isMainPort=True): {main_count} | Medium ports: {med_count}")
    print(f"  Dropped (no usable coordinates): {dropped_no_coords}")
    print("\nTop 10 countries by seaport count:")
    for cc, cnt in top_countries:
        print(f"  {cc}: {cnt}")
    print("\n5 random entries:")
    for sample in random.sample(ports, min(5, len(ports))):
        print(" ", json.dumps(sample))


if __name__ == "__main__":
    build_ports()
