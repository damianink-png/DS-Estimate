"""Generate pinned public test cases for the coating and drawing re-audit."""

import json
import sys

WBDG = "https://www.wbdg.org/FFC/DOD/UFGS/"
WSDOT = "https://wsdot.wa.gov/publications/fulltext/Standards/english/PDF/"
SPECS = (
    ("paints", "09%2090%2000", "ee1c403856b2f92036dfa362331783e26803912a981b630f00c34164e7460edb", 9, 68),
    ("marine", "09%2097%2013.27", "4984df40982e23e8702c1ed0f1bbc4a6f45e313e67d80f0c46b522a5c9f2555c", 12, 35),
    ("steel", "09%2097%2013.16", "cb713ec4136358e74b3a1908e866392aa5087cc167a275d77985c6f88680effc", 16, 39),
)
DRAWINGS = (
    ("wsdot-anchor", "j28.42-01_e.pdf", "d853704ec7c4e2e8da87483189e170967854ccfc3276f3fe39714882b894da1c"),
    ("wsdot-support", "g24.30-02_e.pdf", "eda86d5e3f001892c37904fe5efa61b36cafab83c58c40b0a6712c9e3eb90d3b"),
)

if __name__ == "__main__":
    cases = []
    for case, url, sha, first, last in SPECS:
        for page in range(first, last + 1, 6):
            cases.append(dict(case=f"{case}-{page}", url=WBDG + f"UFGS%20{url}.pdf",
                              sha=sha, first=page, last=page + 5, drawing=False))
    for case, url, sha in DRAWINGS:
        cases.append(dict(case=case, url=WSDOT + url, sha=sha, first=1, last=1, drawing=True))
    if len(sys.argv) > 1 and sys.argv[1] == "focused":
        focused = {"paints-33", "paints-45", "paints-51", "paints-57", "wsdot-anchor", "wsdot-support"}
        cases = [case for case in cases if case["case"] in focused]
    print(json.dumps({"include": cases}, separators=(",", ":")))
