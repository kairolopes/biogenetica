import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'app'))

from analyzer import analyze_file


VCF_SAMPLE = """##fileformat=VCFv4.2
##reference=GRCh38
##INFO=<ID=GENE,Number=1,Type=String,Description=Gene>
##INFO=<ID=Consequence,Number=1,Type=String,Description=Consequence>
##INFO=<ID=HGVSc,Number=1,Type=String,Description=HGVSc>
##INFO=<ID=HGVSp,Number=1,Type=String,Description=HGVSp>
##INFO=<ID=CLNSIG,Number=1,Type=String,Description=ClinVar>
##FORMAT=<ID=GT,Number=1,Type=String,Description=Genotype>
##FORMAT=<ID=DP,Number=1,Type=Integer,Description=Depth>
##FORMAT=<ID=AD,Number=R,Type=Integer,Description=Allele depths>
#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\tSAMPLE
7\t140453136\t.\tA\tT\t120\tPASS\tGENE=BRAF;Consequence=missense_variant;HGVSc=c.1799T>A;HGVSp=p.Val600Glu;CLNSIG=Pathogenic\tGT:DP:AD\t0/1:80:40,40
"""

TSV_SAMPLE = """Chrom\tPos\tRef\tAlt\tGene\tConsequence\tZygosity\tAF\tDP\tClinVar
1\t1000\tG\tA\tGENE1\tframeshift_variant\tHeterozigota\t0.0001\t42\tVUS
1\t1001\tC\tT\tGENE2\tsynonymous_variant\tHeterozigota\t0.12\t35\tBenign
"""


class AnalyzerTests(unittest.TestCase):
    def test_analyze_vcf(self):
        result = analyze_file('sample.vcf', VCF_SAMPLE, {'sequencing_type': 'WES', 'enable_external_lookup': False})
        self.assertEqual(result['file_type'], 'VCF')
        self.assertEqual(result['meta']['reference_genome'], 'GRCh38')
        self.assertEqual(result['stats']['total_variants'], 1)
        self.assertTrue(result['prioritized_variants'])

    def test_analyze_tsv(self):
        result = analyze_file('sample.tsv', TSV_SAMPLE, {'enable_external_lookup': False})
        self.assertEqual(result['file_type'], 'TSV')
        self.assertEqual(result['stats']['total_variants'], 2)
        self.assertIn('frameshift_variant', result['stats']['by_consequence'])
        self.assertTrue(result['report_markdown'].startswith('# Relatório técnico'))


if __name__ == '__main__':
    unittest.main()
