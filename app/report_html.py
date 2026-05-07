from __future__ import annotations

import html
from typing import Any


def render_case_html(case_row: dict[str, Any], base_path: str = "/biogenetica") -> str:
    analysis = case_row.get("analysis") or {}
    report = analysis.get("report_markdown", "")
    title = f"{case_row.get('case_code', 'CASE')} · {case_row.get('patient_label', 'Paciente')}"
    escaped = html.escape(report)
    base_path = base_path.rstrip("/") or ""
    return f"""<!doctype html>
<html lang=\"pt-BR\">
<head>
  <meta charset=\"utf-8\" />
  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\" />
  <title>{html.escape(title)} - NexisX Biogenética</title>
  <style>
    :root {{ --bg:#0b1220; --card:#ffffff; --ink:#111827; --muted:#64748b; --brand1:#2563eb; --brand2:#7c3aed; }}
    body {{ margin:0; background:#e5e7eb; font-family:Inter,Arial,sans-serif; color:var(--ink); }}
    .toolbar {{ position:sticky; top:0; display:flex; gap:12px; justify-content:space-between; align-items:center; padding:14px 20px; background:linear-gradient(135deg,var(--brand1),var(--brand2)); color:white; }}
    .toolbar a,.toolbar button {{ background:rgba(255,255,255,.14); color:white; border:1px solid rgba(255,255,255,.22); border-radius:999px; padding:10px 14px; text-decoration:none; cursor:pointer; }}
    .page {{ max-width:980px; margin:24px auto; background:var(--card); border-radius:24px; box-shadow:0 24px 60px rgba(15,23,42,.15); overflow:hidden; }}
    .hero {{ padding:28px 32px; background:linear-gradient(135deg,#0f172a,#1d4ed8 60%, #7c3aed); color:white; }}
    .hero small {{ opacity:.85; letter-spacing:.08em; text-transform:uppercase; }}
    .hero h1 {{ margin:8px 0 6px; font-size:30px; }}
    .hero p {{ margin:0; color:#dbeafe; }}
    .meta {{ display:grid; grid-template-columns:repeat(4,1fr); gap:12px; padding:20px 32px; background:#f8fafc; border-bottom:1px solid #e2e8f0; }}
    .meta div {{ background:white; border:1px solid #e2e8f0; border-radius:16px; padding:12px; }}
    .meta strong {{ display:block; font-size:12px; color:var(--muted); margin-bottom:6px; text-transform:uppercase; }}
    .content {{ padding:28px 32px 36px; }}
    pre {{ white-space:pre-wrap; line-height:1.6; font-size:14px; margin:0; }}
    @media print {{ .toolbar {{ display:none; }} body {{ background:white; }} .page {{ box-shadow:none; margin:0; max-width:none; border-radius:0; }} }}
    @media (max-width:900px) {{ .meta {{ grid-template-columns:1fr 1fr; }} }}
  </style>
</head>
<body>
  <div class=\"toolbar\">
    <div><strong>NexisX · Biogenética</strong> <span style=\"opacity:.85\">{html.escape(case_row.get('case_code', 'CASE'))}</span></div>
    <div>
      <a href=\"{base_path}/\">Voltar</a>
      <button onclick=\"window.print()\">Salvar em PDF / Imprimir</button>
    </div>
  </div>
  <div class=\"page\">
    <section class=\"hero\">
      <small>www.nexisx.com.br/biogenetica</small>
      <h1>Relatório técnico de análise molecular</h1>
      <p>Exportação com identidade visual pronta para compartilhamento comercial e impressão em PDF.</p>
    </section>
    <section class=\"meta\">
      <div><strong>Caso</strong>{html.escape(case_row.get('case_code', ''))}</div>
      <div><strong>Paciente</strong>{html.escape(case_row.get('patient_label', ''))}</div>
      <div><strong>Arquivo</strong>{html.escape(case_row.get('filename', ''))}</div>
      <div><strong>Criado em</strong>{html.escape(case_row.get('created_at', ''))}</div>
    </section>
    <section class=\"content\">
      <pre>{escaped}</pre>
    </section>
  </div>
</body>
</html>
"""
