from __future__ import annotations

import csv
import io
import json
import statistics
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, UTC
from typing import Any

from external_sources import build_external_evidence

DISCLAIMER_OFFLINE = (
    "Não há acesso externo disponível neste ambiente. Portanto, não é possível consultar "
    "ClinVar, gnomAD, OMIM, COSMIC, Franklin, VarSome, PubMed ou outras bases em tempo real. "
    "A análise será limitada aos dados presentes no arquivo fornecido."
)

DISCLAIMER_ONLINE = (
    "Há acesso externo parcial disponível neste ambiente. Foram realizadas consultas em tempo real apenas às fontes públicas efetivamente integradas e bem-sucedidas nesta execução. "
    "As interpretações continuam condicionadas à qualidade do arquivo, à completude do contexto clínico e à revisão especializada."
)

FINAL_NOTICE = (
    "Esta análise tem finalidade técnico-científica e de apoio à interpretação molecular. "
    "Ela não substitui laudo laboratorial validado, avaliação médica, aconselhamento genético ou revisão por profissional habilitado. "
    "Variantes clinicamente relevantes devem ser confirmadas por método apropriado e interpretadas no contexto clínico completo do paciente. "
    "A classificação de variantes pode mudar com novas evidências científicas."
)

LOW_IMPACT_TERMS = {"synonymous_variant", "intron_variant", "intergenic_variant", "upstream_gene_variant", "downstream_gene_variant"}
HIGH_IMPACT_TERMS = {
    "frameshift_variant",
    "stop_gained",
    "stop_lost",
    "splice_acceptor_variant",
    "splice_donor_variant",
    "start_lost",
    "transcript_ablation",
}
MEDIUM_IMPACT_TERMS = {
    "missense_variant",
    "inframe_insertion",
    "inframe_deletion",
    "protein_altering_variant",
    "splice_region_variant",
}


@dataclass
class Variant:
    gene: str | None = None
    chrom: str | None = None
    pos: str | None = None
    ref: str | None = None
    alt: str | None = None
    variant_id: str | None = None
    consequence: str | None = None
    transcript: str | None = None
    hgvsc: str | None = None
    hgvsp: str | None = None
    zygosity: str | None = None
    genotype: str | None = None
    filter: str | None = None
    qual: str | None = None
    dp: str | None = None
    ad: str | None = None
    vaf: str | None = None
    gq: str | None = None
    af: str | None = None
    clinvar: str | None = None
    disease: str | None = None
    inheritance: str | None = None
    predictors: dict[str, str] | None = None
    info: dict[str, str] | None = None

    def coord(self) -> str:
        pieces = [self.chrom or "?", self.pos or "?", self.ref or "?", self.alt or "?"]
        return ":".join(pieces)


def normalize_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text if text not in {"", ".", "NA", "None", "null"} else None


def parse_info_field(info_text: str) -> dict[str, str]:
    info = {}
    if not info_text or info_text == ".":
        return info
    for item in info_text.split(";"):
        if "=" in item:
            key, value = item.split("=", 1)
            info[key] = value
        else:
            info[item] = "True"
    return info


def parse_vcf(filename: str, content: str, context: dict[str, Any]) -> dict[str, Any]:
    meta = {
        "vcf_version": None,
        "reference_genome": context.get("reference_genome"),
        "samples": [],
        "info_fields": [],
        "format_fields": [],
        "filters": [],
        "annotations_detected": [],
        "pipeline": None,
        "tool_versions": [],
    }
    variants: list[Variant] = []
    info_desc, format_desc, filter_desc = [], [], []
    columns = []

    for line in content.splitlines():
        if line.startswith("##fileformat="):
            meta["vcf_version"] = line.split("=", 1)[1].strip()
        elif line.startswith("##reference=") and not meta.get("reference_genome"):
            meta["reference_genome"] = line.split("=", 1)[1].strip()
        elif line.startswith("##source=") or line.startswith("##GATKCommandLine"):
            meta["pipeline"] = line.split("=", 1)[1].strip()
        elif line.startswith("##INFO="):
            info_desc.append(line)
        elif line.startswith("##FORMAT="):
            format_desc.append(line)
        elif line.startswith("##FILTER="):
            filter_desc.append(line)
        elif line.startswith("##") and "Version" in line:
            meta["tool_versions"].append(line[2:])
        elif line.startswith("#CHROM"):
            columns = line.lstrip("#").split("\t")
            if len(columns) > 8:
                meta["samples"] = columns[9:]
        elif line.startswith("#"):
            continue
        elif line.strip():
            parts = line.split("\t")
            if len(parts) < 8:
                continue
            chrom, pos, variant_id, ref, alt, qual, flt, info_text = parts[:8]
            format_keys = parts[8].split(":") if len(parts) > 8 else []
            sample_values = parts[9].split(":") if len(parts) > 9 else []
            sample_map = {k: sample_values[i] for i, k in enumerate(format_keys) if i < len(sample_values)}
            info = parse_info_field(info_text)
            predictors = {k: v for k, v in info.items() if k in {"CADD", "REVEL", "SIFT", "PolyPhen", "SpliceAI", "MutationTaster", "AlphaMissense"}}
            consequence = info.get("Consequence") or info.get("CSQ") or info.get("ANN")
            gene = info.get("GENE") or info.get("Gene") or info.get("SYMBOL")
            transcript = info.get("Feature") or info.get("Transcript") or info.get("MANE")
            hgvsc = info.get("HGVSc")
            hgvsp = info.get("HGVSp")
            af = info.get("AF") or info.get("gnomAD_AF") or sample_map.get("AF")
            dp = sample_map.get("DP") or info.get("DP")
            ad = sample_map.get("AD") or info.get("AD")
            gq = sample_map.get("GQ") or info.get("GQ")
            vaf = infer_vaf(sample_map, info)
            genotype = sample_map.get("GT")
            zygosity = infer_zygosity(genotype)
            variants.append(
                Variant(
                    gene=normalize_text(gene),
                    chrom=chrom,
                    pos=pos,
                    ref=ref,
                    alt=alt,
                    variant_id=normalize_text(variant_id),
                    consequence=normalize_text(consequence),
                    transcript=normalize_text(transcript),
                    hgvsc=normalize_text(hgvsc),
                    hgvsp=normalize_text(hgvsp),
                    zygosity=zygosity,
                    genotype=normalize_text(genotype),
                    filter=normalize_text(flt),
                    qual=normalize_text(qual),
                    dp=normalize_text(dp),
                    ad=normalize_text(ad),
                    vaf=normalize_text(vaf),
                    gq=normalize_text(gq),
                    af=normalize_text(af),
                    clinvar=normalize_text(info.get("ClinVar") or info.get("CLNSIG")),
                    disease=normalize_text(info.get("Disease") or info.get("OMIM") or info.get("Phenotype")),
                    inheritance=normalize_text(info.get("Inheritance") or info.get("MOI")),
                    predictors=predictors,
                    info=info,
                )
            )

    meta["info_fields"] = extract_ids(info_desc)
    meta["format_fields"] = extract_ids(format_desc)
    meta["filters"] = extract_ids(filter_desc)
    annotations = set()
    for field in meta["info_fields"]:
        if field in {"ANN", "CSQ", "HGVSc", "HGVSp", "SYMBOL", "Gene", "Consequence", "ClinVar", "CLNSIG"}:
            annotations.add(field)
    meta["annotations_detected"] = sorted(annotations)

    structured = build_analysis("VCF", filename, meta, variants, context, columns=columns)
    return structured


def parse_tsv(filename: str, content: str, context: dict[str, Any]) -> dict[str, Any]:
    sample = content[:4096]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters="\t,;")
    except csv.Error:
        dialect = csv.excel_tab
        dialect.delimiter = "\t"
    reader = csv.reader(io.StringIO(content), dialect)
    rows = [row for row in reader if any(cell.strip() for cell in row)]
    if not rows:
        raise ValueError("Arquivo TSV/CSV vazio.")

    header = rows[0]
    has_header = csv.Sniffer().has_header(sample)
    data_rows = rows[1:] if has_header else rows
    normalized_header = [normalize_column_name(col, idx) for idx, col in enumerate(header)] if has_header else [f"column_{i+1}" for i in range(len(header))]

    variants: list[Variant] = []
    for raw in data_rows:
        row = {normalized_header[i]: raw[i].strip() if i < len(raw) else "" for i in range(len(normalized_header))}
        predictors = {k: row.get(k) for k in ["cadd", "revel", "sift", "polyphen", "spliceai", "mutationtaster", "alphamissense"] if normalize_text(row.get(k))}
        genotype = row.get("gt") or row.get("genotype")
        variants.append(
            Variant(
                gene=normalize_text(first_of(row, ["gene", "symbol", "gene_name"])),
                chrom=normalize_text(first_of(row, ["chrom", "chr", "chromosome"])),
                pos=normalize_text(first_of(row, ["pos", "position", "start"])),
                ref=normalize_text(first_of(row, ["ref", "reference"])),
                alt=normalize_text(first_of(row, ["alt", "alternative", "alternate"])),
                variant_id=normalize_text(first_of(row, ["id", "rsid", "dbsnp"])),
                consequence=normalize_text(first_of(row, ["consequence", "effect", "annotation"])),
                transcript=normalize_text(first_of(row, ["transcript", "feature", "nm"])),
                hgvsc=normalize_text(first_of(row, ["hgvsc", "cdna_change"])),
                hgvsp=normalize_text(first_of(row, ["hgvsp", "protein_change"])),
                zygosity=normalize_text(first_of(row, ["zygosity"])) or infer_zygosity(genotype),
                genotype=normalize_text(genotype),
                filter=normalize_text(first_of(row, ["filter"])),
                qual=normalize_text(first_of(row, ["qual", "quality"])),
                dp=normalize_text(first_of(row, ["dp", "depth"])),
                ad=normalize_text(first_of(row, ["ad", "allele_depth"])),
                vaf=normalize_text(first_of(row, ["vaf", "allele_fraction"])),
                gq=normalize_text(first_of(row, ["gq"])),
                af=normalize_text(first_of(row, ["af", "gnomad_af", "maf"])),
                clinvar=normalize_text(first_of(row, ["clinvar", "clinicalsignificance", "clinical_significance"])),
                disease=normalize_text(first_of(row, ["disease", "phenotype", "condition"])),
                inheritance=normalize_text(first_of(row, ["inheritance", "moi"])),
                predictors=predictors,
                info=row,
            )
        )

    meta = {
        "rows": len(data_rows),
        "columns": len(normalized_header),
        "original_columns": header,
        "recognized_columns": [col for col in normalized_header if col in RECOGNIZED_COLUMNS],
        "missing_recommended_columns": [c for c in ["gene", "chrom", "pos", "ref", "alt", "consequence"] if c not in normalized_header],
        "origin_probable": infer_tsv_origin(header),
        "annotated": is_tsv_annotated(normalized_header),
        "has_header": has_header,
        "delimiter": dialect.delimiter,
    }
    structured = build_analysis("TSV", filename, meta, variants, context, columns=normalized_header)
    return structured


RECOGNIZED_COLUMNS = {
    "chrom", "chr", "chromosome", "pos", "position", "start", "ref", "reference", "alt", "alternative", "alternate",
    "gene", "symbol", "gene_name", "transcript", "feature", "nm", "consequence", "effect", "annotation", "hgvsc", "hgvsp",
    "af", "gnomad_af", "maf", "gt", "genotype", "zygosity", "dp", "depth", "ad", "allele_depth", "vaf", "allele_fraction",
    "qual", "quality", "filter", "gq", "clinvar", "clinicalsignificance", "clinical_significance", "cadd", "revel", "sift",
    "polyphen", "spliceai", "mutationtaster", "alphamissense"
}


def normalize_column_name(name: str, idx: int) -> str:
    base = (name or f"column_{idx+1}").strip().lower().replace(" ", "_").replace("-", "_")
    return "".join(ch for ch in base if ch.isalnum() or ch == "_") or f"column_{idx+1}"


def first_of(row: dict[str, str], keys: list[str]) -> str | None:
    for key in keys:
        if key in row and normalize_text(row[key]) is not None:
            return row[key]
    return None


def infer_tsv_origin(header: list[str]) -> str:
    joined = " ".join(header).lower()
    if "annovar" in joined:
        return "Provável exportação derivada de ANNOVAR"
    if "vep" in joined or "csq" in joined:
        return "Provável exportação derivada de VEP"
    if "clinvar" in joined and "gnomad" in joined:
        return "Provável TSV anotado por pipeline clínico/bioinformático"
    return "Origem não identificada com segurança"


def is_tsv_annotated(columns: list[str]) -> bool:
    return any(col in columns for col in ["gene", "consequence", "hgvsc", "hgvsp", "clinvar", "cadd", "revel"])


def extract_ids(lines: list[str]) -> list[str]:
    ids = []
    for line in lines:
        marker = "ID="
        if marker in line:
            ids.append(line.split(marker, 1)[1].split(",", 1)[0].strip(">"))
    return ids


def infer_zygosity(gt: str | None) -> str | None:
    gt = normalize_text(gt)
    if not gt:
        return None
    if gt in {"0/1", "0|1", "1/0", "1|0"}:
        return "Heterozigota"
    if gt in {"1/1", "1|1"}:
        return "Homozigota alternante"
    if gt in {"0/0", "0|0"}:
        return "Homozigota referência"
    if gt in {"1", "0", "./.", ".|."}:
        return "Não determinado"
    return "Não determinado"


def infer_vaf(sample_map: dict[str, str], info: dict[str, str]) -> str | None:
    if sample_map.get("AF"):
        return sample_map["AF"]
    if info.get("AF"):
        return info["AF"]
    ad = sample_map.get("AD") or info.get("AD")
    if ad and "," in ad:
        try:
            ref, alt = ad.split(",")[:2]
            ref_f = float(ref)
            alt_f = float(alt)
            total = ref_f + alt_f
            if total > 0:
                return f"{alt_f / total:.4f}"
        except Exception:
            return None
    return None


def variant_type(v: Variant) -> str:
    if v.ref and v.alt:
        if len(v.ref) == 1 and len(v.alt) == 1:
            return "SNV"
        if len(v.ref) < len(v.alt):
            return "Inserção"
        if len(v.ref) > len(v.alt):
            return "Deleção"
    return "Indeterminado"


def classify_priority(v: Variant) -> tuple[str, str, str]:
    consequence = (v.consequence or "").lower()
    clinvar = (v.clinvar or "").lower()
    af = parse_float(v.af)
    filter_ok = (v.filter or "PASS").upper() in {"PASS", "."}

    if any(term in clinvar for term in ["pathogenic", "patog", "likely_pathogenic", "provavelmente patog"]):
        return "Nível 1 — Alta prioridade", "Provavelmente patogênica/Patogênica (preliminar)", "Há sinal clínico no campo ClinVar/CLNSIG do próprio arquivo."
    if any(term in consequence for term in HIGH_IMPACT_TERMS) and (af is None or af < 0.01) and filter_ok:
        return "Nível 1 — Alta prioridade", "VUS / potencialmente relevante", "Impacto funcional forte e raridade aparente nos dados presentes."
    if any(term in consequence for term in MEDIUM_IMPACT_TERMS) and (af is None or af < 0.05):
        return "Nível 2 — Prioridade intermediária", "VUS (preliminar)", "Impacto plausível com frequência não alta nos dados presentes."
    if any(term in consequence for term in LOW_IMPACT_TERMS) or (af is not None and af >= 0.05):
        return "Nível 4 — Provavelmente sem relevância clínica", "Provavelmente benigna / sem priorização", "Baixo impacto aparente ou frequência elevada nos dados presentes."
    return "Nível 3 — Baixa prioridade", "VUS (preliminar)", "Evidência insuficiente para priorização forte."


def parse_float(value: str | None) -> float | None:
    value = normalize_text(value)
    if value is None:
        return None
    try:
        if "," in value and value.count(",") == 1 and "." not in value:
            value = value.replace(",", ".")
        return float(value)
    except Exception:
        return None


def qc_flags(v: Variant) -> list[str]:
    flags = []
    dp = parse_float(v.dp)
    gq = parse_float(v.gq)
    qual = parse_float(v.qual)
    filt = (v.filter or "PASS").upper()
    if dp is not None and dp < 10:
        flags.append("DP baixo (<10)")
    if gq is not None and gq < 20:
        flags.append("GQ baixo (<20)")
    if qual is not None and qual < 30:
        flags.append("QUAL baixo (<30)")
    if filt not in {"PASS", "."}:
        flags.append(f"Filtro diferente de PASS: {v.filter}")
    return flags


def summarize_metrics(variants: list[Variant]) -> dict[str, Any]:
    dps = [parse_float(v.dp) for v in variants if parse_float(v.dp) is not None]
    quals = [parse_float(v.qual) for v in variants if parse_float(v.qual) is not None]
    vafs = [parse_float(v.vaf) for v in variants if parse_float(v.vaf) is not None]
    return {
        "dp_median": median_or_none(dps),
        "qual_median": median_or_none(quals),
        "vaf_median": median_or_none(vafs),
        "metrics_present": sorted({m for v in variants for m in ["DP" if v.dp else None, "AD" if v.ad else None, "VAF" if v.vaf else None, "GQ" if v.gq else None, "QUAL" if v.qual else None, "FILTER" if v.filter else None] if m}),
    }


def median_or_none(values: list[float]) -> float | None:
    return round(statistics.median(values), 4) if values else None


def build_analysis(file_type: str, filename: str, meta: dict[str, Any], variants: list[Variant], context: dict[str, Any], columns: list[str]) -> dict[str, Any]:
    stats = build_stats(variants)
    prioritized_variants_raw: list[Variant] = []
    priority_meta: dict[str, tuple[str, str]] = {}
    low_quality = []
    for v in variants:
        priority, classification, justification = classify_priority(v)
        flags = qc_flags(v)
        if priority.startswith("Nível 1") or priority.startswith("Nível 2"):
            prioritized_variants_raw.append(v)
            priority_meta[v.coord()] = (classification, justification)
        if flags:
            low_quality.append({"variant": v.coord(), "flags": flags})

    external_enabled = context.get("enable_external_lookup", True)
    external_result = build_external_evidence(prioritized_variants_raw, max_variants=5) if external_enabled and prioritized_variants_raw else None
    external_by_coord = external_result.by_variant if external_result else {}

    prioritized = []
    vus = []
    for v in variants:
        priority, classification, justification = classify_priority(v)
        flags = qc_flags(v)
        external = external_by_coord.get(v.coord())
        record = build_variant_record(v, priority, classification, justification, flags, context, external)
        if priority.startswith("Nível 1") or priority.startswith("Nível 2"):
            prioritized.append(record)
        if str(record.get("Classificação final", "")).startswith("VUS"):
            vus.append(record)

    query_mode = external_result.mode if external_result else "offline"
    disclaimer = DISCLAIMER_ONLINE if query_mode == "online" else DISCLAIMER_OFFLINE
    structured = {
        "analysis_id": f"analysis-{datetime.now(UTC).strftime('%Y%m%d%H%M%S')}",
        "filename": filename,
        "file_type": file_type,
        "analysis_date_utc": datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"),
        "meta": meta,
        "context": context,
        "stats": stats,
        "metrics_summary": summarize_metrics(variants),
        "prioritized_variants": prioritized[:20],
        "vus_variants": vus[:20],
        "low_quality_variants": low_quality[:50],
        "limitations": build_limitations(file_type, meta, context, variants, query_mode, external_result.notes if external_result else []),
        "query_mode": query_mode,
        "external_sources": {
            "sources_consulted": external_result.sources_consulted if external_result else [],
            "source_versions": external_result.source_versions if external_result else {},
            "notes": external_result.notes if external_result else [],
        },
        "external_evidence_by_variant": external_by_coord,
        "offline_disclaimer": disclaimer,
        "final_notice": FINAL_NOTICE,
    }
    structured["report_markdown"] = render_report(structured)
    return structured


def build_stats(variants: list[Variant]) -> dict[str, Any]:
    type_counter = Counter(variant_type(v) for v in variants)
    chrom_counter = Counter(v.chrom or "Desconhecido" for v in variants)
    gene_counter = Counter(v.gene or "Não informado" for v in variants)
    consequence_counter = Counter((v.consequence or "Não informada").split(",")[0] for v in variants)
    zygosity_counter = Counter(v.zygosity or "Não informada" for v in variants)
    pass_count = sum(1 for v in variants if (v.filter or "PASS").upper() in {"PASS", "."})
    rare_count = sum(1 for v in variants if (parse_float(v.af) is not None and parse_float(v.af) < 0.01) or v.af is None)
    high_priority_count = 0
    for v in variants:
        priority, _, _ = classify_priority(v)
        if priority.startswith("Nível 1"):
            high_priority_count += 1
    return {
        "total_variants": len(variants),
        "by_type": dict(type_counter),
        "by_chromosome": dict(chrom_counter),
        "by_gene_top20": dict(gene_counter.most_common(20)),
        "by_consequence": dict(consequence_counter),
        "by_zygosity": dict(zygosity_counter),
        "pass": pass_count,
        "non_pass": max(len(variants) - pass_count, 0),
        "rare_or_frequency_missing": rare_count,
        "high_priority": high_priority_count,
    }


def build_variant_record(v: Variant, priority: str, classification: str, justification: str, qc: list[str], context: dict[str, Any], external: dict[str, Any] | None = None) -> dict[str, Any]:
    acmg_applied = []
    acmg_not_applied = [
        {"criterion": "PVS1/PS/PM/PP/BA/BS/BP", "reason": "Aplicação formal completa ainda depende de curadoria clínica, gene-específica e revisão humana."}
    ]
    if any(term in (v.consequence or "").lower() for term in HIGH_IMPACT_TERMS):
        acmg_applied.append({"criterion": "PVS1_supporting (preliminar, não definitivo)", "strength": "supporting", "reason": "Consequência com possível perda de função aparente no arquivo, exigindo confirmação de mecanismo gene-específico."})
    freq_value = parse_float(v.af)
    ensembl_gnomad = extract_external_gnomad_frequency(external)
    if freq_value is None and ensembl_gnomad is not None:
        freq_value = ensembl_gnomad
    if freq_value is not None and freq_value >= 0.05:
        acmg_applied.append({"criterion": "BS1_supporting (preliminar)", "strength": "supporting", "reason": "Frequência aparente elevada para contexto mendeliano raro, se aplicável."})

    clinvar_text = v.clinvar or summarize_external_clinvar(external)
    ensembl_data = ((external or {}).get("ensembl") or {})
    if not v.transcript and ensembl_data.get("transcript_id"):
        transcript = ensembl_data.get("transcript_id")
    else:
        transcript = v.transcript
    disease = v.disease or summarize_external_disease(external)
    computational = predictors_text(v.predictors)
    if ensembl_data:
        computational += supplement_ensembl_predictive_text(external)
    classification = refine_classification(classification, external)
    justification = enrich_interpretation(justification, external)

    return {
        "Gene": v.gene or external_gene_symbol(external) or "Essa informação não está disponível no arquivo fornecido.",
        "Variante": f"{v.ref or '?'}>{v.alt or '?'}",
        "Transcrito": transcript or "Essa informação não está disponível no arquivo fornecido.",
        "Coordenada": v.coord(),
        "Zigosidade": v.zygosity or "Essa informação não está disponível no arquivo fornecido.",
        "Tipo": variant_type(v),
        "Consequência": v.consequence or external_consequence(external) or "Essa informação não está disponível no arquivo fornecido.",
        "Frequência populacional": format_population_frequency(v.af, external),
        "ClinVar": clinvar_text,
        "Doença associada": disease,
        "Herança": v.inheritance or "Informação não disponível nos dados fornecidos ou nas bases consultadas.",
        "Evidências populacionais": summarize_population_evidence(v, external),
        "Evidências clínicas": summarize_clinical_evidence(context, external),
        "Evidências funcionais": summarize_functional_evidence(v, external),
        "Evidências computacionais": computational,
        "Critérios ACMG/AMP aplicados": acmg_applied or ["Nenhum critério formal aplicável com segurança apenas com os dados presentes e nas consultas públicas automáticas."],
        "Critérios ACMG/AMP não aplicados": acmg_not_applied,
        "Classificação final": classification,
        "Grau de confiança": confidence_text(external, qc),
        "Interpretação": justification,
        "Limitações": "; ".join(qc) if qc else summarize_limitations_per_variant(external),
        "Recomendação": recommendation_for_variant(priority, qc, external),
        "Nível de prioridade": priority,
        "Fontes externas": summarize_sources(external),
    }


def predictors_text(predictors: dict[str, str] | None) -> str:
    if not predictors:
        return "Informação não disponível nos dados fornecidos ou nas bases consultadas."
    return "; ".join(f"{k}={v}" for k, v in predictors.items())


def external_gene_symbol(external: dict[str, Any] | None) -> str | None:
    return ((external or {}).get("ensembl") or {}).get("gene_symbol")


def external_consequence(external: dict[str, Any] | None) -> str | None:
    return ((external or {}).get("ensembl") or {}).get("most_severe_consequence")


def extract_external_gnomad_frequency(external: dict[str, Any] | None) -> float | None:
    pops = ((external or {}).get("ensembl") or {}).get("gnomad") or []
    preferred = [p.get("frequency") for p in pops if p.get("population") == "gnomADe:ALL" and p.get("frequency") is not None]
    if preferred:
        return float(preferred[0])
    values = [p.get("frequency") for p in pops if p.get("frequency") is not None]
    return float(min(values)) if values else None


def format_population_frequency(raw_af: str | None, external: dict[str, Any] | None) -> str:
    if raw_af:
        return raw_af
    freq = extract_external_gnomad_frequency(external)
    if freq is not None:
        return f"gnomAD (Ensembl): {freq:.6g}"
    return "Informação não disponível nos dados fornecidos ou nas bases consultadas."


def summarize_external_clinvar(external: dict[str, Any] | None) -> str:
    clinvar = (external or {}).get("clinvar") or {}
    records = clinvar.get("records") or []
    if records:
        first = records[0]
        parts = [first.get("germline_classification"), first.get("review_status"), first.get("accession")]
        return " | ".join(part for part in parts if part) or "Registro ClinVar encontrado, mas sem resumo suficiente."
    if clinvar.get("matches") == 0:
        return "Nenhum registro ClinVar encontrado na busca automatizada."
    return "Informação não disponível nos dados fornecidos ou nas bases consultadas."


def summarize_external_disease(external: dict[str, Any] | None) -> str:
    clinvar = (external or {}).get("clinvar") or {}
    records = clinvar.get("records") or []
    if records and records[0].get("title"):
        return records[0]["title"]
    return "Informação não disponível nos dados fornecidos ou nas bases consultadas."


def supplement_ensembl_predictive_text(external: dict[str, Any] | None) -> str:
    ensembl = (external or {}).get("ensembl") or {}
    pieces = []
    if ensembl.get("impact"):
        pieces.append(f"Ensembl impact={ensembl['impact']}")
    if ensembl.get("mane_select"):
        pieces.append(f"MANE={ensembl['mane_select']}")
    return ("; " + "; ".join(pieces)) if pieces else ""


def summarize_population_evidence(v: Variant, external: dict[str, Any] | None) -> str:
    parts = []
    if v.af:
        parts.append(f"Frequência no arquivo: {v.af}")
    pops = ((external or {}).get("ensembl") or {}).get("gnomad") or []
    if pops:
        shown = ", ".join(f"{p['population']}={p['frequency']}" for p in pops[:4] if p.get('frequency') is not None)
        if shown:
            parts.append(f"gnomAD via Ensembl: {shown}")
    if not parts:
        return "Informação populacional insuficiente nos dados presentes e nas consultas externas realizadas."
    return " | ".join(parts)


def summarize_clinical_evidence(context: dict[str, Any], external: dict[str, Any] | None) -> str:
    phenotype = context.get("phenotype") or "Fenótipo não informado."
    clinvar = (external or {}).get("clinvar") or {}
    pubmed = (external or {}).get("pubmed") or {}
    parts = [f"Contexto clínico fornecido: {phenotype}"]
    if clinvar.get("records"):
        first = clinvar["records"][0]
        if first.get("germline_classification"):
            parts.append(f"ClinVar: {first['germline_classification']}")
        if first.get("review_status"):
            parts.append(f"review status: {first['review_status']}")
    if pubmed.get("match_count") is not None:
        parts.append(f"PubMed: {pubmed['match_count']} resultado(s) para a busca automatizada")
    return " | ".join(parts)


def summarize_functional_evidence(v: Variant, external: dict[str, Any] | None) -> str:
    ensembl = (external or {}).get("ensembl") or {}
    parts = [f"Consequência observada/anotada: {v.consequence or ensembl.get('most_severe_consequence') or 'não disponível'}"]
    if ensembl.get("impact"):
        parts.append(f"impacto Ensembl: {ensembl['impact']}")
    if v.hgvsp or ensembl.get("hgvsp"):
        parts.append(f"HGVSp: {v.hgvsp or ensembl.get('hgvsp')}")
    return " | ".join(parts)


def refine_classification(classification: str, external: dict[str, Any] | None) -> str:
    clinvar_text = summarize_external_clinvar(external).lower()
    if "pathogenic" in clinvar_text and "confl" not in clinvar_text:
        return "Provavelmente patogênica/Patogênica (preliminar, com suporte externo)"
    if "benign" in clinvar_text:
        return "Provavelmente benigna/Benigna (preliminar, com suporte externo)"
    return classification


def enrich_interpretation(justification: str, external: dict[str, Any] | None) -> str:
    extras = []
    ensembl = (external or {}).get("ensembl") or {}
    if ensembl.get("rsid"):
        extras.append(f"rsID identificado: {ensembl['rsid']}")
    if ensembl.get("most_severe_consequence"):
        extras.append(f"Ensembl aponta consequência mais severa: {ensembl['most_severe_consequence']}")
    clinvar = (external or {}).get("clinvar") or {}
    if clinvar.get("matches"):
        extras.append(f"ClinVar retornou {clinvar['matches']} registro(s)")
    if extras:
        return justification + " " + " | ".join(extras)
    return justification


def confidence_text(external: dict[str, Any] | None, qc: list[str]) -> str:
    if qc:
        return "Baixo a moderado; há alertas técnicos que reduzem a confiança da chamada."
    if external and ((external.get("clinvar") or {}).get("records") or (external.get("ensembl") or {}).get("rsid")):
        return "Moderado; há enriquecimento externo automatizado, mas ainda sem curadoria clínica formal completa."
    return "Baixo a moderado, dependendo da completude do arquivo e das métricas técnicas."


def summarize_limitations_per_variant(external: dict[str, Any] | None) -> str:
    errors = (external or {}).get("errors") or []
    if errors:
        return "Consultas externas parciais/limitadas: " + " | ".join(errors)
    return "Sem alerta técnico evidente nas métricas presentes; ainda assim exige validação contextual e revisão especializada."


def summarize_sources(external: dict[str, Any] | None) -> str:
    if not external:
        return "Nenhuma consulta externa realizada para esta variante."
    sources = []
    if external.get("ensembl"):
        sources.append("Ensembl REST")
    if external.get("clinvar"):
        sources.append("ClinVar / NCBI")
    if external.get("pubmed"):
        sources.append("PubMed / NCBI")
    return ", ".join(sources) if sources else "Consultas externas sem retorno aproveitável."


def recommendation_for_variant(priority: str, qc: list[str], external: dict[str, Any] | None = None) -> str:
    recs = []
    if priority.startswith("Nível 1"):
        recs.append("Validar por método ortogonal, se clinicamente relevante.")
        recs.append("Correlacionar com fenótipo e padrão de herança.")
    elif priority.startswith("Nível 2"):
        recs.append("Considerar segregação familiar e revisão especializada.")
    else:
        recs.append("Reavaliar conforme dados clínicos adicionais e futuras evidências.")
    if external and ((external.get("pubmed") or {}).get("match_count", 0) > 0):
        recs.append("Revisar literatura primária recuperada via PubMed antes de conclusão forte.")
    if qc:
        recs.append("Revisar métricas técnicas antes de qualquer inferência forte.")
    return " ".join(recs)


def build_limitations(file_type: str, meta: dict[str, Any], context: dict[str, Any], variants: list[Variant], query_mode: str, external_notes: list[str]) -> list[str]:
    limitations = [DISCLAIMER_ONLINE if query_mode == "online" else DISCLAIMER_OFFLINE]
    if not context.get("phenotype"):
        limitations.append("Ausência de fenótipo clínico informado limita correlação genótipo-fenótipo.")
    if not context.get("family_history"):
        limitations.append("Ausência de histórico familiar limita análise de segregação e herança.")
    if file_type == "TSV" and not summarize_metrics(variants)["metrics_present"]:
        limitations.append("O arquivo TSV não contém métricas técnicas suficientes para avaliação completa da qualidade da chamada da variante.")
    if file_type == "VCF" and not meta.get("reference_genome"):
        limitations.append("Genoma de referência não identificado no cabeçalho nem no contexto enviado.")
    limitations.extend(external_notes[:8])
    limitations.append("CNVs e variantes estruturais não podem ser avaliadas adequadamente sem dados específicos.")
    limitations.append("Variantes podem ser reclassificadas com novas evidências científicas.")
    return limitations


def render_report(data: dict[str, Any]) -> str:
    lines = []
    meta = data["meta"]
    stats = data["stats"]
    ctx = data["context"]
    lines.append("# Relatório técnico de análise molecular")
    lines.append("")
    lines.append("## 1. Identificação da análise")
    lines.append(f"- tipo de arquivo analisado: {data['file_type']}")
    lines.append(f"- nome do arquivo: {data['filename']}")
    lines.append(f"- data da análise: {data['analysis_date_utc']}")
    lines.append(f"- genoma de referência, se informado: {meta.get('reference_genome') or 'Essa informação não está disponível no arquivo fornecido.'}")
    lines.append(f"- tipo de sequenciamento, se informado: {ctx.get('sequencing_type') or 'Essa informação não está disponível no arquivo fornecido.'}")
    lines.append(f"- tipo de amostra, se informado: {ctx.get('sample_type') or 'Essa informação não está disponível no arquivo fornecido.'}")
    lines.append(f"- ferramentas ou bases identificadas: {format_tools(meta)}")
    lines.append(f"- modo de consulta externa: {data.get('query_mode', 'offline')}")
    lines.append(f"- limitações iniciais: {data['offline_disclaimer']}")
    lines.append("")
    lines.append("## 2. Estrutura do arquivo")
    if data["file_type"] == "VCF":
        lines.append(f"- versão do VCF: {meta.get('vcf_version') or 'Essa informação não está disponível no arquivo fornecido.'}")
        lines.append(f"- campos INFO: {', '.join(meta.get('info_fields', [])) or 'Nenhum identificado'}")
        lines.append(f"- campos FORMAT: {', '.join(meta.get('format_fields', [])) or 'Nenhum identificado'}")
        lines.append(f"- amostras: {', '.join(meta.get('samples', [])) or 'Nenhuma identificada'}")
        lines.append(f"- filtros: {', '.join(meta.get('filters', [])) or 'Nenhum identificado'}")
        lines.append(f"- anotações disponíveis: {', '.join(meta.get('annotations_detected', [])) or 'Nenhuma anotação padronizada detectada'}")
    else:
        lines.append(f"- número de linhas: {meta.get('rows')}")
        lines.append(f"- número de colunas: {meta.get('columns')}")
        lines.append(f"- colunas reconhecidas: {', '.join(meta.get('recognized_columns', [])) or 'Nenhuma'}")
        lines.append(f"- colunas ausentes: {', '.join(meta.get('missing_recommended_columns', [])) or 'Nenhuma limitação crítica entre os campos mínimos avaliados'}")
        lines.append(f"- origem provável: {meta.get('origin_probable')}")
        lines.append(f"- se é TSV bruto ou anotado: {'TSV anotado' if meta.get('annotated') else 'TSV bruto/fracamente anotado'}")
    lines.append("")
    lines.append("## 3. Estatísticas gerais")
    lines.extend(render_dict_list("- total de variantes", stats.get("total_variants")))
    lines.extend(render_keyed_block("- variantes por tipo", stats.get("by_type", {})))
    lines.extend(render_keyed_block("- variantes por cromossomo", stats.get("by_chromosome", {})))
    lines.extend(render_keyed_block("- variantes por gene", stats.get("by_gene_top20", {})))
    lines.extend(render_keyed_block("- variantes por consequência funcional", stats.get("by_consequence", {})))
    lines.extend(render_keyed_block("- variantes por zigosidade", stats.get("by_zygosity", {})))
    lines.append(f"- variantes PASS/não PASS: {stats.get('pass')}/{stats.get('non_pass')}")
    lines.append(f"- variantes raras ou sem frequência informada: {stats.get('rare_or_frequency_missing')}")
    lines.append(f"- variantes de alta prioridade: {stats.get('high_priority')}")
    lines.append("")
    lines.append("## 4. Controle de qualidade")
    metrics = data["metrics_summary"]
    lines.append(f"- métricas disponíveis: {', '.join(metrics.get('metrics_present', [])) or 'Nenhuma'}")
    lines.append(f"- mediana de DP: {metrics.get('dp_median') if metrics.get('dp_median') is not None else 'Não disponível'}")
    lines.append(f"- mediana de QUAL: {metrics.get('qual_median') if metrics.get('qual_median') is not None else 'Não disponível'}")
    lines.append(f"- mediana de VAF: {metrics.get('vaf_median') if metrics.get('vaf_median') is not None else 'Não disponível'}")
    lines.append(f"- variantes com baixa qualidade: {len(data['low_quality_variants'])}")
    lines.append("- observações sobre confiabilidade da chamada: ver alertas técnicos específicos por variante priorizada.")
    if data.get('external_sources', {}).get('sources_consulted'):
        lines.append(f"- fontes externas consultadas nesta execução: {', '.join(data['external_sources']['sources_consulted'])}")
    lines.append("")
    lines.append("## 5. Tabela de variantes prioritárias")
    if data["prioritized_variants"]:
        for item in data["prioritized_variants"]:
            lines.extend(render_variant_block(item))
            lines.append("")
    else:
        lines.append("Nenhuma variante atingiu Nível 1 ou Nível 2 com base nos dados presentes e nas consultas automatizadas disponíveis.")
    lines.append("## 6. Discussão individual das variantes relevantes")
    if data["prioritized_variants"]:
        for item in data["prioritized_variants"]:
            lines.append(f"### {item['Gene']} — {item['Coordenada']}")
            lines.append(f"- função do gene: {gene_function_text(item)}")
            lines.append(f"- doença associada: {item['Doença associada']}")
            lines.append(f"- mecanismo molecular: inferência limitada à consequência {item['Consequência']}.")
            lines.append(f"- evidência populacional: {item['Evidências populacionais']}")
            lines.append(f"- evidência clínica: {item['Evidências clínicas']}")
            lines.append(f"- evidência funcional: {item['Evidências funcionais']}")
            lines.append(f"- evidência computacional: {item['Evidências computacionais']}")
            lines.append(f"- compatibilidade com o fenótipo: {ctx.get('phenotype') or 'Fenótipo não informado; compatibilidade não pode ser avaliada de forma robusta.'}")
            lines.append(f"- interpretação da zigosidade: {item['Zigosidade']}")
            lines.append(f"- critérios ACMG/AMP aplicados: {json.dumps(item['Critérios ACMG/AMP aplicados'], ensure_ascii=False)}")
            lines.append(f"- limitações: {item['Limitações']}")
            lines.append(f"- recomendação: {item['Recomendação']}")
            lines.append("")
    else:
        lines.append("Sem variantes relevantes suficientes para discussão aprofundada com os dados atuais e as consultas automatizadas disponíveis.")
        lines.append("")
    lines.append("## 7. Variantes de significado incerto")
    if data["vus_variants"]:
        for item in data["vus_variants"][:10]:
            lines.append(f"- {item['Gene']} {item['Coordenada']}: motivo da incerteza = evidência ainda insuficiente para classificação robusta, mesmo após leitura do arquivo e consultas automatizadas disponíveis.")
            lines.append("  - o que ajudaria na reclassificação: fenótipo estruturado, segregação familiar, revisão especializada, validação ortogonal e consulta a bases atualizadas.")
    else:
        lines.append("Nenhuma VUS destacada além das variantes já resumidas.")
    lines.append("")
    lines.append("## 8. Recomendações finais")
    lines.append("- Validar variantes clinicamente relevantes por método apropriado, quando indicado.")
    lines.append("- Correlacionar com fenótipo, herança esperada e histórico familiar.")
    lines.append("- Revisar achados externos automaticamente recuperados antes de qualquer decisão clínica forte.")
    lines.append("- Considerar reanálise periódica do exoma/genoma.")
    lines.append("")
    lines.append("## 9. Limitações da análise")
    for item in data["limitations"]:
        lines.append(f"- {item}")
    lines.append("")
    lines.append("## 10. Conclusão")
    lines.append(f"- principais achados: {len(data['prioritized_variants'])} variantes priorizadas em análise preliminar {data.get('query_mode', 'offline')}.")
    lines.append(f"- variantes mais relevantes: {', '.join(v['Gene'] for v in data['prioritized_variants'][:5]) or 'Nenhuma destacada'}")
    lines.append("- classificação final: preliminar e dependente de revisão externa especializada quando aplicável.")
    lines.append("- nível de confiança: condicionado à qualidade do arquivo, ao contexto clínico e ao escopo das consultas externas automatizadas realizadas.")
    lines.append("- necessidade de validação: sim, para qualquer achado clinicamente relevante.")
    lines.append("- próximos passos: complementar contexto clínico, validar achados e revisar em ambiente com bases auditáveis.")
    lines.append("")
    lines.append(FINAL_NOTICE)
    return "\n".join(lines)


def gene_function_text(item: dict[str, Any]) -> str:
    sources = item.get("Fontes externas", "")
    if "Ensembl" in sources:
        return "Consulta automatizada ao Ensembl foi realizada para recuperar consequência/transcrito, mas a função biológica detalhada do gene ainda deve ser confirmada em base curada e revisão especializada."
    return "Essa interpretação exige consulta a banco especializado externo adicional e revisão especializada."


def format_tools(meta: dict[str, Any]) -> str:
    tools = []
    if meta.get("pipeline"):
        tools.append(meta["pipeline"])
    if meta.get("annotations_detected"):
        tools.append("anotações detectadas: " + ", ".join(meta["annotations_detected"]))
    if not tools and meta.get("origin_probable"):
        tools.append(meta["origin_probable"])
    return "; ".join(tools) if tools else "Nenhuma ferramenta identificada com segurança"


def render_dict_list(label: str, value: Any) -> list[str]:
    return [f"{label}: {value}"]


def render_keyed_block(label: str, mapping: dict[str, Any]) -> list[str]:
    lines = [f"{label}:"]
    if not mapping:
        lines.append("  - Nenhum dado")
        return lines
    for key, value in mapping.items():
        lines.append(f"  - {key}: {value}")
    return lines


def render_variant_block(item: dict[str, Any]) -> list[str]:
    lines = []
    order = [
        "Gene", "Variante", "Coordenada", "Transcrito", "Zigosidade", "Tipo", "Consequência", "Frequência populacional", "ClinVar", "Doença associada", "Herança", "Evidências computacionais", "Critérios ACMG/AMP aplicados", "Classificação final", "Nível de prioridade", "Interpretação", "Recomendação", "Fontes externas"
    ]
    for key in order:
        value = item.get(key)
        if isinstance(value, list):
            value = json.dumps(value, ensure_ascii=False)
        lines.append(f"- {key}: {value}")
    return lines


def detect_file_type(filename: str, content: str) -> str:
    lower = filename.lower()
    if lower.endswith(".vcf") or lower.endswith(".vcf.gz") or content.startswith("##fileformat=VCF"):
        return "VCF"
    if lower.endswith(".tsv") or lower.endswith(".txt"):
        return "TSV"
    if "\t" in content.splitlines()[0]:
        return "TSV"
    raise ValueError("Não foi possível identificar o tipo do arquivo como VCF ou TSV.")


def analyze_file(filename: str, content: str, context: dict[str, Any] | None = None) -> dict[str, Any]:
    context = context or {}
    file_type = detect_file_type(filename, content)
    if file_type == "VCF":
        return parse_vcf(filename, content, context)
    return parse_tsv(filename, content, context)
