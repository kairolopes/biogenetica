from __future__ import annotations

import json
import sqlite3
from datetime import datetime, UTC
from pathlib import Path
from typing import Any

from report_html import render_case_html

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
DB_PATH = DATA_DIR / "sara_exoma.db"
EXPORTS_DIR = DATA_DIR / "exports"


def ensure_storage() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS cases (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                case_code TEXT NOT NULL,
                patient_label TEXT,
                filename TEXT NOT NULL,
                file_type TEXT NOT NULL,
                created_at TEXT NOT NULL,
                phenotype TEXT,
                clinical_hypothesis TEXT,
                sample_type TEXT,
                sequencing_type TEXT,
                reference_genome TEXT,
                priority_count INTEGER NOT NULL DEFAULT 0,
                analysis_json TEXT NOT NULL,
                report_markdown TEXT NOT NULL
            )
            """
        )
        conn.commit()
    finally:
        conn.close()


def save_case(filename: str, file_type: str, context: dict[str, Any], analysis: dict[str, Any]) -> dict[str, Any]:
    ensure_storage()
    created_at = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    case_code = context.get("case_code") or f"CASE-{datetime.now(UTC).strftime('%Y%m%d-%H%M%S')}"
    patient_label = context.get("patient_label") or "Caso sem identificação nominal"
    analysis_json = json.dumps(analysis, ensure_ascii=False)
    report_markdown = analysis.get("report_markdown", "")
    conn = sqlite3.connect(DB_PATH)
    try:
        cur = conn.execute(
            """
            INSERT INTO cases (
                case_code, patient_label, filename, file_type, created_at,
                phenotype, clinical_hypothesis, sample_type, sequencing_type,
                reference_genome, priority_count, analysis_json, report_markdown
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                case_code,
                patient_label,
                filename,
                file_type,
                created_at,
                context.get("phenotype"),
                context.get("clinical_hypothesis"),
                context.get("sample_type"),
                context.get("sequencing_type"),
                context.get("reference_genome"),
                len(analysis.get("prioritized_variants", [])),
                analysis_json,
                report_markdown,
            ),
        )
        conn.commit()
        case_id = cur.lastrowid
    finally:
        conn.close()
    saved = get_case(case_id)
    export_case(saved)
    return saved


def list_cases(limit: int = 100) -> list[dict[str, Any]]:
    ensure_storage()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            """
            SELECT id, case_code, patient_label, filename, file_type, created_at,
                   phenotype, clinical_hypothesis, sample_type, sequencing_type,
                   reference_genome, priority_count
            FROM cases
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def get_case(case_id: int) -> dict[str, Any]:
    ensure_storage()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        row = conn.execute("SELECT * FROM cases WHERE id = ?", (case_id,)).fetchone()
        if not row:
            raise KeyError(f"Caso {case_id} não encontrado.")
        item = dict(row)
        item["analysis"] = json.loads(item.pop("analysis_json"))
        return item
    finally:
        conn.close()


def export_case(case_row: dict[str, Any], base_path: str = "/biogenetica") -> None:
    ensure_storage()
    stem = f"{case_row['case_code'].lower().replace(' ', '-').replace('/', '-')}-{case_row['id']}"
    analysis = case_row.get("analysis") or {}
    (EXPORTS_DIR / f"{stem}.md").write_text(analysis.get("report_markdown", ""), encoding="utf-8")
    (EXPORTS_DIR / f"{stem}.json").write_text(json.dumps(analysis, ensure_ascii=False, indent=2), encoding="utf-8")
    (EXPORTS_DIR / f"{stem}.html").write_text(render_case_html(case_row, base_path=base_path), encoding="utf-8")
