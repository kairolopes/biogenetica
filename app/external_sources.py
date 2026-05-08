from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote_plus
from urllib.request import Request, urlopen

USER_AGENT = "SaraExomaPlatform/0.3 (+https://www.nexisx.com.br/biogenetica)"


@dataclass
class ExternalLookupResult:
    mode: str
    sources_consulted: list[str]
    source_versions: dict[str, str]
    by_variant: dict[str, dict[str, Any]]
    notes: list[str]


def fetch_json(url: str, timeout: int = 20) -> Any:
    req = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urlopen(req, timeout=timeout) as resp:
        payload = resp.read().decode("utf-8")
        return json.loads(payload)


def safe_fetch_json(url: str, timeout: int = 20) -> tuple[Any | None, str | None]:
    try:
        return fetch_json(url, timeout=timeout), None
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as exc:
        return None, str(exc)


def build_external_evidence(variants: list[Any], max_variants: int = 5) -> ExternalLookupResult:
    by_variant: dict[str, dict[str, Any]] = {}
    notes: list[str] = []
    sources_consulted = ["ClinVar (NCBI E-utilities)", "PubMed (NCBI E-utilities)", "Ensembl REST"]
    source_versions: dict[str, str] = {
        "ClinVar": "NCBI E-utilities live",
        "PubMed": "NCBI E-utilities live",
        "Ensembl": "REST live",
    }

    for variant in variants[:max_variants]:
        coord = variant.coord()
        evidence: dict[str, Any] = {
            "query_term": variant_query_term(variant),
            "clinvar": None,
            "ensembl": None,
            "pubmed": None,
            "errors": [],
        }

        ensembl = lookup_ensembl(variant)
        if ensembl.get("error"):
            evidence["errors"].append(f"Ensembl: {ensembl['error']}")
        else:
            evidence["ensembl"] = ensembl

        rsid = (ensembl.get("rsid") if isinstance(ensembl, dict) else None) or normalize_id(variant.variant_id)
        clinvar = lookup_clinvar(variant, rsid=rsid)
        if clinvar.get("error"):
            evidence["errors"].append(f"ClinVar: {clinvar['error']}")
        else:
            evidence["clinvar"] = clinvar

        pubmed = lookup_pubmed(variant, rsid=rsid)
        if pubmed.get("error"):
            evidence["errors"].append(f"PubMed: {pubmed['error']}")
        else:
            evidence["pubmed"] = pubmed

        if evidence["errors"]:
            notes.append(f"Consulta externa parcial para {coord}: {' | '.join(evidence['errors'])}")
        by_variant[coord] = evidence
        time.sleep(0.12)

    mode = "online" if by_variant else "offline"
    return ExternalLookupResult(mode=mode, sources_consulted=sources_consulted, source_versions=source_versions, by_variant=by_variant, notes=notes)


def variant_query_term(variant: Any) -> str:
    pieces = [variant.gene, variant.hgvsp, variant.hgvsc, normalize_id(variant.variant_id), variant.coord()]
    for piece in pieces:
        if piece and piece not in {'.', '?'}:
            return str(piece)
    return variant.coord()


def normalize_id(value: str | None) -> str | None:
    if not value:
        return None
    value = str(value).strip()
    return value if value and value != "." else None


def lookup_ensembl(variant: Any) -> dict[str, Any]:
    chrom, pos, ref, alt = variant.chrom, variant.pos, variant.ref, variant.alt
    if not all([chrom, pos, ref, alt]):
        return {"error": "coordenadas insuficientes para consulta Ensembl"}
    url = f"https://rest.ensembl.org/vep/human/region/{chrom}:{pos}-{pos}/{ref}/{alt}?content-type=application/json"
    payload, error = safe_fetch_json(url)
    if error or not payload:
        return {"error": error or "resposta vazia do Ensembl"}
    first = payload[0]
    tc = (first.get("transcript_consequences") or [{}])[0]
    coloc = first.get("colocated_variants") or []
    rsid = None
    gnomad = []
    clinical_significance = []
    if coloc:
        rsid = coloc[0].get("id")
        if rsid:
            var_url = f"https://rest.ensembl.org/variation/human/{rsid}?content-type=application/json;pops=1;phenotypes=1"
            var_payload, var_error = safe_fetch_json(var_url)
            if not var_error and var_payload:
                gnomad = extract_gnomad(var_payload.get("populations") or [])
                clinical_significance = var_payload.get("clinical_significance") or []
            elif var_error:
                return {
                    "most_severe_consequence": first.get("most_severe_consequence"),
                    "gene_symbol": tc.get("gene_symbol"),
                    "transcript_id": tc.get("transcript_id"),
                    "hgvsc": tc.get("hgvsc"),
                    "hgvsp": tc.get("hgvsp"),
                    "rsid": rsid,
                    "error": f"falha ao obter detalhes do rsID no Ensembl: {var_error}",
                }
    return {
        "most_severe_consequence": first.get("most_severe_consequence"),
        "gene_symbol": tc.get("gene_symbol"),
        "transcript_id": tc.get("transcript_id"),
        "hgvsc": tc.get("hgvsc"),
        "hgvsp": tc.get("hgvsp"),
        "protein_start": tc.get("protein_start"),
        "protein_end": tc.get("protein_end"),
        "impact": tc.get("impact"),
        "canonical": tc.get("canonical"),
        "mane_select": tc.get("mane_select"),
        "rsid": rsid,
        "clinical_significance": clinical_significance,
        "gnomad": gnomad,
        "source": "Ensembl REST",
    }


def extract_gnomad(populations: list[dict[str, Any]]) -> list[dict[str, Any]]:
    results = []
    for item in populations:
        pop = item.get("population") or ""
        if pop.startswith("gnomAD") or pop.startswith("gnomADe") or pop.startswith("gnomADg"):
            results.append({
                "population": pop,
                "allele": item.get("allele"),
                "allele_count": item.get("allele_count"),
                "frequency": item.get("frequency"),
            })
    return results[:12]


def lookup_clinvar(variant: Any, rsid: str | None = None) -> dict[str, Any]:
    terms = []
    if rsid:
        terms.append(rsid)
    if variant.hgvsc:
        terms.append(variant.hgvsc)
    if variant.hgvsp:
        terms.append(variant.hgvsp)
    if variant.gene and variant.pos:
        terms.append(f"{variant.gene}[gene] AND {variant.pos}")
    if not terms:
        return {"error": "termo insuficiente para ClinVar"}

    search_term = quote_plus(terms[0])
    search_url = f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?db=clinvar&term={search_term}&retmode=json&retmax=3"
    search_payload, error = safe_fetch_json(search_url)
    if error or not search_payload:
        return {"error": error or "resposta vazia no ClinVar"}
    ids = ((search_payload.get("esearchresult") or {}).get("idlist")) or []
    if not ids:
        return {"matches": 0, "summary": "Nenhum registro ClinVar encontrado para o termo consultado.", "search_term": terms[0]}

    summary_url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?db=clinvar&id=" + ",".join(ids) + "&retmode=json"
    summary_payload, sum_error = safe_fetch_json(summary_url)
    if sum_error or not summary_payload:
        return {"error": sum_error or "falha ao resumir registros ClinVar", "search_term": terms[0], "ids": ids}

    result = summary_payload.get("result") or {}
    items = []
    for uid in result.get("uids", [])[:3]:
        row = result.get(uid) or {}
        items.append({
            "accession": row.get("accession"),
            "title": row.get("title"),
            "germline_classification": ((row.get("germline_classification") or {}).get("description")),
            "review_status": row.get("clinical_significance", {}).get("review_status"),
            "variation_set": row.get("variation_set", []),
        })
    return {
        "matches": len(ids),
        "search_term": terms[0],
        "records": items,
        "source": "ClinVar / NCBI E-utilities",
    }


def lookup_pubmed(variant: Any, rsid: str | None = None) -> dict[str, Any]:
    terms = []
    if variant.gene and variant.hgvsp:
        terms.append(f"{variant.gene} {variant.hgvsp}")
    if variant.gene and variant.hgvsc:
        terms.append(f"{variant.gene} {variant.hgvsc}")
    if rsid:
        terms.append(rsid)
    if variant.gene:
        terms.append(variant.gene)
    term = terms[0] if terms else variant.coord()
    url = f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?db=pubmed&term={quote_plus(term)}&retmode=json&retmax=5&sort=relevance"
    payload, error = safe_fetch_json(url)
    if error or not payload:
        return {"error": error or "resposta vazia do PubMed"}
    result = payload.get("esearchresult") or {}
    return {
        "search_term": term,
        "match_count": int(result.get("count", 0)),
        "pmids": (result.get("idlist") or [])[:5],
        "source": "PubMed / NCBI E-utilities",
    }
