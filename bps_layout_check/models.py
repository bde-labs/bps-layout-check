from __future__ import annotations
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

@dataclass
class Finding:
    file: str
    row: int
    check_id: str
    severity: str
    message: str

@dataclass
class Result:
    file: str
    layout: str = 'unknown'
    bom: bool = False
    rows: List[List[str]] = field(default_factory=list)
    findings: List[Finding] = field(default_factory=list)
    totals: Optional[dict] = None
    fatal: bool = False
    data_start: int = 3
    duplicate_keys: Set[Tuple[str, str]] = field(default_factory=set)
    metrics: Dict[Tuple[str, str], Tuple[int, str, List[Optional[int]]]] = field(default_factory=dict)

    def add(self, row: int, check: str, severity: str, message: str) -> None:
        self.findings.append(Finding(self.file, row, check, severity, message))
