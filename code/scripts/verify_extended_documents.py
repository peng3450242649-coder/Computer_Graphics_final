"""Verify the integrated release without rewriting the historical manifest."""
import csv
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET
import zipfile
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'deliverables/release_20261210_extended'
RECORD = ROOT / 'run_outputs/release_20261210_extended'
NS = {'a': 'http://schemas.openxmlformats.org/drawingml/2006/main'}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    data = json.loads((OUT/'build/report_data.json').read_text(encoding='utf-8'))
    pdf_path = ROOT/'output/pdf/Constrained_Tree_Final_Report_20261210_extended.pdf'
    pdf = PdfReader(pdf_path)
    assert len(pdf.pages) == 13
    assert all(len(p.extract_text()) > 100 for p in pdf.pages)
    assert '受限庭院中的程序化树木生成' in pdf.pages[0].extract_text()
    assert '32 项测试' in pdf.pages[7].extract_text()
    with (ROOT/'run_outputs/m2plus_20261209/paired_intervals.csv').open(encoding='utf-8-sig',newline='') as stream:
        rows = list(csv.DictReader(stream))
    for actual, scene in zip(data['plus_rows'][1:], ('one-wall','narrow','corridor-0.60')):
        coverage = next(r for r in rows if r['scene']==scene and r['metric']=='coverage_pp')
        timing = next(r for r in rows if r['scene']==scene and r['metric']=='generation_ms')
        assert actual[1:] == [f"{float(coverage['mean']):+.3f}",
            f"[{float(coverage['ci95_lower']):+.3f}, {float(coverage['ci95_upper']):+.3f}]",
            f"{float(timing['mean']):+.2f}"]
    with (ROOT/'run_outputs/asymmetric_20261210/statistics/paired_intervals.csv').open(encoding='utf-8-sig',newline='') as stream:
        asymmetric = list(csv.DictReader(stream))
    pdf_results = ''.join(pdf.pages[11].extract_text().split())
    for actual, scene in zip(data['asymmetric_rows'][1:], ('offset-walls','l-corner','partial-screen')):
        coverage = next(r for r in asymmetric if r['scene']==scene and r['metric']=='coverage_pp')
        timing = next(r for r in asymmetric if r['scene']==scene and r['metric']=='generation_ms')
        assert actual[1:] == [f"{float(coverage['mean']):+.3f}",
            f"[{float(coverage['ci95_lower']):+.3f}, {float(coverage['ci95_upper']):+.3f}]",
            f"{coverage['positive_seeds']} / {coverage['negative_seeds']}",f"{float(timing['mean']):+.2f}"]
        for value in actual:
            assert ''.join(value.split()) in pdf_results, value
        for bound in ('ci95_lower','ci95_upper'):
            assert f"{float(timing[bound]):.2f}" in pdf_results
    for name in ('guided_demo.mp4','guided_demo.json'):
        assert sha(OUT/'media'/name) == sha(ROOT/'deliverables/tour_20261210'/name)
    pptx = OUT/'Constrained_Tree_Extended.pptx'
    table_inputs = {5:['main_ci'],6:['sensitivity_rows'],7:['width_rows'],
                    9:['cost_rows','performance_rows'],10:['plus_rows'],12:['asymmetric_rows']}
    cells = 0
    with zipfile.ZipFile(pptx) as package:
        with zipfile.ZipFile(ROOT/'deliverables/release_20261210/Constrained_Tree_Final.pptx') as original:
            for slide in (2,3,5,6,7,9,10):
                def table_values(archive):
                    xml = ET.fromstring(archive.read(f'ppt/slides/slide{slide}.xml'))
                    return [[[''.join(c.itertext()) for c in row.findall('a:tc',NS)]
                             for row in table.findall('a:tr',NS)] for table in xml.findall('.//a:tbl',NS)]
                assert table_values(package) == table_values(original), slide
        for slide, keys in table_inputs.items():
            xml = ET.fromstring(package.read(f'ppt/slides/slide{slide}.xml'))
            tables = xml.findall('.//a:tbl',NS)
            assert len(tables) == len(keys)
            for table, key in zip(tables,keys):
                actual = [[''.join(c.itertext()) for c in r.findall('a:tc',NS)] for r in table.findall('a:tr',NS)]
                expected = [[v.replace('\n',' ') for v in row] for row in data[key]]
                assert actual == expected, (slide,key)
                cells += sum(map(len,actual))
        for slide in range(1,17):
            xml = ET.fromstring(package.read(f'ppt/notesSlides/notesSlide{slide}.xml'))
            paragraphs = xml.findall('.//a:p',NS)
            values = [''.join(p.itertext()) for p in paragraphs]
            for heading in ('Notes','Sources'):
                index = values.index(heading)
                assert paragraphs[index].find('a:r/a:rPr',NS).get('b') == '1'
                assert paragraphs[index+1].find('a:pPr/a:buChar',NS) is not None
            i = values.index('Sources')
            assert values[i-2:i] == ['','']
    receipt = json.loads((RECORD/'presentation.validation.json').read_text(encoding='utf-8'))
    assert receipt['finalSha256'] == sha(pptx)
    assert receipt['presentationLayout']['finding_count'] == 0
    assert receipt['firstPartyImport']['passed']
    result = dict(pdf_pages=13,editable_slides=16,native_tables=9,
        quantitative_table_cells_including_headers_checked=cells,speaker_note_pages_checked=16,
        m2plus_table_checked_against_source_csv=True,asymmetric_table_checked_against_source_csv=True,
        asymmetric_pdf_values_checked=True,historical_native_tables_preserved=8,
        tour_files_identical=True,pdf_sha256=sha(pdf_path),pptx_sha256=sha(pptx),
        native_powerpoint_execution_tested=False)
    (RECORD/'documents_verification.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
