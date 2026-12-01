"""
Validates computed sea route distances for 20+ well-known port pairs
against published maritime reference distances (nautical miles).

Usage:
  python scripts/validate_routes.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.ports_data import get_port
from core.sea_router import compute_sea_route

# Published reference sea distances (nautical miles)
REFERENCE_PAIRS = [
    ("CNSHA", "NLRTM", "Shanghai - Rotterdam", 10525),
    ("INNSA", "NLRTM", "Mumbai (JNPT) - Rotterdam", 6335),
    ("SGSIN", "USLAX", "Singapore - Los Angeles", 7670),
    ("CNSHA", "USLAX", "Shanghai - Los Angeles", 5708),
    ("SGSIN", "NLRTM", "Singapore - Rotterdam", 8288),
    ("AEJEA", "NLRTM", "Jebel Ali - Rotterdam", 6140),
    ("INNSA", "SGSIN", "Mumbai (JNPT) - Singapore", 2441),
    ("JPTYO", "USLAX", "Tokyo - Los Angeles", 4839),
    ("DEHAM", "USNYC", "Hamburg - New York", 3540),
    ("NLRTM", "USNYC", "Rotterdam - New York", 3315),
    ("CNSHA", "SGSIN", "Shanghai - Singapore", 2210),
    ("KRPUS", "USLAX", "Busan - Los Angeles", 5230),
    ("SGSIN", "AEJEA", "Singapore - Jebel Ali", 3450),
    ("EGPSD", "NLRTM", "Port Said - Rotterdam", 3220),
    ("EGPSD", "SGSIN", "Port Said - Singapore", 5020),
    ("USLAX", "USNYC", "Los Angeles - New York (Panama)", 4930),
    ("BRSSZ", "NLRTM", "Santos - Rotterdam", 5330),
    ("ZADUR", "NLRTM", "Durban - Rotterdam", 6880),
    ("AUSYD", "SGSIN", "Sydney - Singapore", 4305),
    ("HKHKG", "NLRTM", "Hong Kong - Rotterdam", 9740),
    ("LKCMB", "NLRTM", "Colombo - Rotterdam", 6710),
    ("INMAA", "SGSIN", "Chennai - Singapore", 1590),
]


def main() -> None:
    print(f"{'Port Pair':<34} {'Ref (nm)':>9} {'Calc (nm)':>10} {'Error %':>9}  {'Status'}")
    print("-" * 76)

    flagged = 0
    checked = 0
    for orig_code, dest_code, label, ref_nm in REFERENCE_PAIRS:
        orig = get_port(orig_code)
        dest = get_port(dest_code)
        if not orig or not dest:
            print(f"{label:<34} {ref_nm:>9} {'MISSING':>10} {'-':>9}  SKIPPED")
            continue

        res = compute_sea_route(orig, dest, speed_knots=14.0)
        calc_nm = res["distance_nm"]
        err_pct = abs(calc_nm - ref_nm) / ref_nm * 100.0
        status = "FLAG (>5%)" if err_pct > 5.0 else "OK"
        if err_pct > 5.0:
            flagged += 1
        checked += 1
        print(f"{label:<34} {ref_nm:>9.0f} {calc_nm:>10.1f} {err_pct:>8.2f}%  {status}")

    print("-" * 76)
    print(f"Validated {checked} pairs | Flagged (>5%): {flagged}")


if __name__ == "__main__":
    main()
