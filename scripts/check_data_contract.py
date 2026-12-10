#!/usr/bin/env python3
"""Cross-check enum values of the ERD (docs/2_design.md, Mermaid erDiagram)
against enums of the API contract (docs/api/openapi.yaml).

An ERD attribute line looks like:  booking_status status "confirmed | cancelled | completed"
"""
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
spec = yaml.safe_load((ROOT / "docs/api/openapi.yaml").read_text(encoding="utf-8"))
design = (ROOT / "docs/2_design.md").read_text(encoding="utf-8")
schemas = spec["components"]["schemas"]

# ERD enum type -> function returning the OpenAPI enum
MAPPING = {
    "user_role": lambda: schemas["User"]["properties"]["role"]["enum"],
    "workspace_type": lambda: schemas["WorkspaceType"]["enum"],
    "booking_kind": lambda: schemas["Booking"]["properties"]["kind"]["enum"],
    "booking_status": lambda: schemas["BookingStatus"]["enum"],
    "parser_type": lambda: schemas["Proposal"]["properties"]["parser"]["enum"],
}

erd_blocks = re.findall(r"```mermaid\nerDiagram\n(.*?)```", design, re.S)
if not erd_blocks:
    sys.exit("No erDiagram block found in docs/2_design.md")

found, errors = {}, []
for line in erd_blocks[0].splitlines():
    m = re.match(r'\s+(\w+)\s+\w+(?:\s+[A-Z, ]+)?\s+"([^"]+)"', line)
    if m and m.group(1) in MAPPING:
        found[m.group(1)] = sorted(v.strip() for v in m.group(2).split("|"))

for enum, getter in MAPPING.items():
    api = sorted(getter())
    erd = found.get(enum)
    if erd is None:
        errors.append(f"{enum}: not found in ERD")
    elif erd != api:
        errors.append(f"{enum}: ERD {erd} != OpenAPI {api}")
    else:
        print(f"{enum}: OK {api}")

print("\n".join(errors))
sys.exit(1 if errors else 0)
