"""
Builds data/grid_carbon_intensity.json from Ember Yearly Electricity Data
(datasets/Grid Carbon Intensity by Country/release_generation_yearly_global.csv),
keyed by ISO 3166-1 alpha-2 country code (matching data/ports.json).
"""

import csv
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EMBER_CSV = os.path.join(
    ROOT, "datasets", "Grid Carbon Intensity by Country", "release_generation_yearly_global.csv"
)
PORTS_JSON = os.path.join(ROOT, "data", "ports.json")
OUT_JSON = os.path.join(ROOT, "data", "grid_carbon_intensity.json")

# Standard ISO 3166-1 alpha-3 -> alpha-2 mapping
ISO3_TO_ISO2 = {
    "AFG": "AF", "ALB": "AL", "DZA": "DZ", "ASM": "AS", "AND": "AD", "AGO": "AO",
    "AIA": "AI", "ATA": "AQ", "ATG": "AG", "ARG": "AR", "ARM": "AM", "ABW": "AW",
    "AUS": "AU", "AUT": "AT", "AZE": "AZ", "BHS": "BS", "BHR": "BH", "BGD": "BD",
    "BRB": "BB", "BLR": "BY", "BEL": "BE", "BLZ": "BZ", "BEN": "BJ", "BMU": "BM",
    "BTN": "BT", "BOL": "BO", "BES": "BQ", "BIH": "BA", "BWA": "BW", "BRA": "BR",
    "VGB": "VG", "BRN": "BN", "BGR": "BG", "BFA": "BF", "BDI": "BI", "CPV": "CV",
    "KHM": "KH", "CMR": "CM", "CAN": "CA", "CYM": "KY", "CAF": "CF", "TCD": "TD",
    "CHL": "CL", "CHN": "CN", "COL": "CO", "COM": "KM", "COG": "CG", "COD": "CD",
    "COK": "CK", "CRI": "CR", "CIV": "CI", "HRV": "HR", "CUB": "CU", "CUW": "CW",
    "CYP": "CY", "CZE": "CZ", "DNK": "DK", "DJI": "DJ", "DMA": "DM", "DOM": "DO",
    "ECU": "EC", "EGY": "EG", "SLV": "SV", "GNQ": "GQ", "ERI": "ER", "EST": "EE",
    "SWZ": "SZ", "ETH": "ET", "FLK": "FK", "FRO": "FO", "FJI": "FJ", "FIN": "FI",
    "FRA": "FR", "GUF": "GF", "PYF": "PF", "GAB": "GA", "GMB": "GM", "GEO": "GE",
    "DEU": "DE", "GHA": "GH", "GIB": "GI", "GRC": "GR", "GRL": "GL", "GRD": "GD",
    "GLP": "GP", "GUM": "GU", "GTM": "GT", "GIN": "GN", "GNB": "GW", "GUY": "GY",
    "HTI": "HT", "HND": "HN", "HKG": "HK", "HUN": "HU", "ISL": "IS", "IND": "IN",
    "IDN": "ID", "IRN": "IR", "IRQ": "IQ", "IRL": "IE", "ISR": "IL", "ITA": "IT",
    "JAM": "JM", "JPN": "JP", "JOR": "JO", "KAZ": "KZ", "KEN": "KE", "KIR": "KI",
    "PRK": "KP", "KOR": "KR", "XKX": "XK", "KWT": "KW", "KGZ": "KG", "LAO": "LA",
    "LVA": "LV", "LBN": "LB", "LSO": "LS", "LBR": "LR", "LBY": "LY", "LIE": "LI",
    "LTU": "LT", "LUX": "LU", "MAC": "MO", "MDG": "MG", "MWI": "MW", "MYS": "MY",
    "MDV": "MV", "MLI": "ML", "MLT": "MT", "MHL": "MH", "MTQ": "MQ", "MRT": "MR",
    "MUS": "MU", "MYT": "YT", "MEX": "MX", "FSM": "FM", "MDA": "MD", "MCO": "MC",
    "MNG": "MN", "MNE": "ME", "MSR": "MS", "MAR": "MA", "MOZ": "MZ", "MMR": "MM",
    "NAM": "NA", "NRU": "NR", "NPL": "NP", "NLD": "NL", "NCL": "NC", "NZL": "NZ",
    "NIC": "NI", "NER": "NE", "NGA": "NG", "NIU": "NU", "MKD": "MK", "NOR": "NO",
    "OMN": "OM", "PAK": "PK", "PLW": "PW", "PSE": "PS", "PAN": "PA", "PNG": "PG",
    "PRY": "PY", "PER": "PE", "PHL": "PH", "POL": "PL", "PRT": "PT", "PRI": "PR",
    "QAT": "QA", "REU": "RE", "ROU": "RO", "RUS": "RU", "RWA": "RW", "KNA": "KN",
    "LCA": "LC", "SPM": "PM", "VCT": "VC", "WSM": "WS", "STP": "ST", "SAU": "SA",
    "SEN": "SN", "SRB": "RS", "SYC": "SC", "SLE": "SL", "SGP": "SG", "SXM": "SX",
    "SVK": "SK", "SVN": "SI", "SLB": "SB", "SOM": "SO", "ZAF": "ZA", "SSD": "SS",
    "ESP": "ES", "LKA": "LK", "SDN": "SD", "SUR": "SR", "SWE": "SE", "CHE": "CH",
    "SYR": "SY", "TWN": "TW", "TJK": "TJ", "TZA": "TZ", "THA": "TH", "TLS": "TL",
    "TGO": "TG", "TON": "TO", "TTO": "TT", "TUN": "TN", "TUR": "TR", "TKM": "TM",
    "TCA": "TC", "TUV": "TV", "UGA": "UG", "UKR": "UA", "ARE": "AE", "GBR": "GB",
    "USA": "US", "URY": "UY", "UZB": "UZ", "VUT": "VU", "VEN": "VE", "VNM": "VN",
    "VIR": "VI", "YEM": "YE", "ZMB": "ZM", "ZWE": "ZW",
}


def main() -> None:
    latest_by_iso3 = {}
    world_latest = None

    with open(EMBER_CSV, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["Electricity source"] != "Total generation":
                continue
            val_str = row.get("Emissions intensity (gCO2e/kWh)", "")
            if not val_str:
                continue
            yr = int(row["Year"])
            val = round(float(val_str), 2)
            iso3 = row.get("ISO 3 code", "").strip()

            if row.get("Area") == "World":
                if world_latest is None or yr > world_latest[0]:
                    world_latest = (yr, val)
            elif iso3:
                if iso3 not in latest_by_iso3 or yr > latest_by_iso3[iso3][0]:
                    latest_by_iso3[iso3] = (yr, val, row["Area"])

    countries = {}
    for iso3, (yr, val, area) in sorted(latest_by_iso3.items()):
        iso2 = ISO3_TO_ISO2.get(iso3)
        if iso2:
            countries[iso2] = {
                "country": area,
                "iso3": iso3,
                "year": yr,
                "gco2_per_kwh": val,
            }

    payload = {
        "source": "Ember Yearly Electricity Data (release_generation_yearly_global.csv)",
        "metric": "Emissions intensity (gCO2e/kWh) - Total generation",
        "world_default_gco2_per_kwh": world_latest[1] if world_latest else 475.0,
        "world_default_year": world_latest[0] if world_latest else 2024,
        "countries": countries,
    }

    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)

    with open(PORTS_JSON, encoding="utf-8") as f:
        ports = json.load(f)
    port_countries = {p.get("country") for p in ports if p.get("country")}
    covered = port_countries & set(countries.keys())
    print(f"Wrote {len(countries)} countries to {OUT_JSON}")
    print(f"World default: {payload['world_default_gco2_per_kwh']} gCO2e/kWh ({payload['world_default_year']})")
    print(f"Port countries covered: {len(covered)}/{len(port_countries)}")


if __name__ == "__main__":
    main()
