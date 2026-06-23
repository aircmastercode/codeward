"""SARIF 2.1.0 output for GitHub code scanning / CI integration."""

from __future__ import annotations

import json

from .. import __version__
from ..models import ScanReport

_SARIF_SCHEMA = "https://json.schemastore.org/sarif-2.1.0.json"


def render(report: ScanReport) -> str:
    rules: dict[str, dict] = {}
    results: list[dict] = []

    for f in report.sorted_findings():
        if f.rule_id not in rules:
            rules[f.rule_id] = {
                "id": f.rule_id,
                "name": f.rule_id.replace("/", "-"),
                "shortDescription": {"text": f.title},
                "defaultConfiguration": {"level": f.severity.sarif_level},
                "properties": {"check": f.check.value},
            }
        result = {
            "ruleId": f.rule_id,
            "level": f.severity.sarif_level,
            "message": {"text": f"{f.title}: {f.detail}"},
        }
        if f.file:
            region: dict = {}
            if f.line:
                region["startLine"] = f.line
            result["locations"] = [
                {
                    "physicalLocation": {
                        "artifactLocation": {"uri": f.file},
                        **({"region": region} if region else {}),
                    }
                }
            ]
        if f.remediation:
            result["properties"] = {"remediation": f.remediation}
        results.append(result)

    doc = {
        "$schema": _SARIF_SCHEMA,
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "CodeWard",
                        "informationUri": "https://github.com/codeward/codeward",
                        "version": __version__,
                        "rules": list(rules.values()),
                    }
                },
                "results": results,
            }
        ],
    }
    return json.dumps(doc, indent=2)
