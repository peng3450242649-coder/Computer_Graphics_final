"""Check exported artifacts against their frozen numeric and geometry sources."""
import csv
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET
import zipfile

import numpy as np
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'deliverables'
NS = {'a': 'http://schemas.openxmlformats.org/drawingml/2006/main'}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def text(element):
    return ''.join(element.itertext())


def main():
    data = json.loads((OUT / 'build/report_data.json').read_text(encoding='utf-8'))
    pdf = PdfReader(ROOT / 'output/pdf/Constrained_Tree_Final_Report.pdf')
    assert len(pdf.pages) == 9
    assert all(len(p.extract_text()) > 100 for p in pdf.pages)
    assert '受限庭院中的程序化树木生成' in pdf.pages[0].extract_text()
    pptx = OUT / 'Constrained_Tree_Final.pptx'
    checked_cells = 0
    table_inputs = {5: ['main_ci'], 6: ['sensitivity_rows'], 7: ['width_rows'], 9: ['cost_rows', 'performance_rows']}
    with zipfile.ZipFile(pptx) as package:
        for slide, keys in table_inputs.items():
            xml = ET.fromstring(package.read(f'ppt/slides/slide{slide}.xml'))
            tables = xml.findall('.//a:tbl', NS)
            assert len(tables) == len(keys)
            for table, key in zip(tables, keys):
                actual = [[text(c) for c in r.findall('a:tc', NS)] for r in table.findall('a:tr', NS)]
                expected = [[value.replace('\n', ' ') for value in row] for row in data[key]]
                assert actual == expected, (slide, key)
                checked_cells += sum(len(row) for row in actual)
        for slide in range(1, 12):
            xml = ET.fromstring(package.read(f'ppt/notesSlides/notesSlide{slide}.xml'))
            paragraphs = xml.findall('.//a:p', NS)
            values = [text(p) for p in paragraphs]
            for heading in ['Notes', 'Sources']:
                index = values.index(heading)
                assert paragraphs[index].find('a:r/a:rPr', NS).get('b') == '1'
                assert paragraphs[index+1].find('a:pPr/a:buChar', NS) is not None
            sources_index = values.index('Sources')
            assert values[sources_index-2:sources_index] == ['', '']
    receipt = json.loads((ROOT / 'run_outputs/presentation_20261209/presentation.validation.json').read_text(encoding='utf-8'))
    assert receipt['finalSha256'] == sha(pptx)
    assert receipt['presentationLayout']['finding_count'] == 0
    assert receipt['firstPartyImport']['passed']
    videos = []
    for metadata_path in sorted((OUT / 'media').glob('*.json')):
        metadata = json.loads(metadata_path.read_text(encoding='utf-8'))
        source = ROOT / 'run_outputs' / metadata['source_results']
        skeleton = source / 'skeletons' / f"{metadata['scene']}_seed{metadata['seed']}.npz"
        assert sha(skeleton) == metadata['skeleton_sha256']
        assert sha(source / 'runs.csv') == metadata['runs_csv_sha256']
        assert metadata['decode_passed'] and not metadata['geometry_regenerated']
        with np.load(skeleton) as saved:
            frames = 0
            max_round = max(len(saved[f'{method}_batches']) for method in ['M0', 'M1', 'M2'])
            assert len(metadata['frame_schedule']) == max_round + 1
            for round_, frame in enumerate(metadata['frame_schedule']):
                assert frame['round'] == round_ and frame['first_frame'] == frames
                for method in ['M0', 'M1', 'M2']:
                    expected = len(saved['seed_nodes']) + int(saved[f'{method}_batches'][:round_].sum())
                    assert frame['visible_nodes'][method] == expected
                frames += frame['frames']
            assert frames == metadata['frames']
            assert frames / metadata['fps'] == metadata['duration_seconds']
        videos.append(dict(file=metadata_path.with_suffix('.mp4').name, frames=frames, rounds=max_round, source_hashes_passed=True))
    sources = [ROOT / 'CG_Final_Project_Proposal.pdf']
    for directory in ['final_20261209', 'width_study_20261209']:
        base = ROOT / 'run_outputs' / directory
        sources.extend(base / name for name in ['protocol.json', 'runs.csv', 'summary.csv', 'statistics/paired_intervals.csv'])
    sources.extend(ROOT / name for name in ['run_outputs/final_20261209/analysis/sensitivity.csv', 'run_outputs/development/performance_summary.csv'])
    files = [OUT / name for name in ['README.md', 'FINAL_REPORT.md', 'SPEAKER_NOTES.md', 'Constrained_Tree_Final.pptx']]
    files.append(ROOT / 'output/pdf/Constrained_Tree_Final_Report.pdf')
    files.extend(p for p in (OUT / 'media').iterdir() if p.is_file())
    manifest = {'sources': {p.relative_to(ROOT).as_posix(): sha(p) for p in sources}, 'outputs': {p.relative_to(ROOT).as_posix(): sha(p) for p in files}}
    (OUT / 'MANIFEST.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    result = dict(pdf_pages=9, editable_slides=11, numeric_table_cells_checked=checked_cells,
                  speaker_note_pages_checked=11, package_and_font_checks_passed=True, videos=videos,
                  native_powerpoint_execution_tested=False)
    target = ROOT / 'run_outputs/presentation_20261209/deliverables_verification.json'
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    main()
