"""Archive the integrated documents and extend the existing inventory."""
import hashlib
import json
from pathlib import Path
import re
import shutil

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT/'deliverables/release_20261210_extended'
RECORD = ROOT/'run_outputs/release_20261210_extended'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, data):
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def main():
    previous = json.loads((RECORD/'deliverables_manifest_before.json').read_text(encoding='utf-8'))
    preserved = 0
    for entries in previous.values():
        for relative, expected in entries.items():
            if relative == 'deliverables/README.md':
                continue
            assert digest(ROOT/relative) == expected, relative
            preserved += 1
    documents = [ROOT/name for name in ('DEVELOPMENT_PLAN.md','EXPERIMENT_LOG.md',
        'code/README.md','code/DEMO.md','deliverables/README.md',
        'deliverables/release_20261210_extended/README.md')]
    links = 0
    for doc in documents:
        for link in re.findall(r'\]\(([^)]+)\)',doc.read_text(encoding='utf-8')):
            if '://' in link or link.startswith('#'): continue
            assert (doc.parent/link.split('#')[0]).exists(), (doc,link)
            links += 1
    sources = documents + [ROOT/'code/scripts'/name for name in (
        'build_extended_report.py','build_extended_presentation.mjs','inspect_extended_source.mjs',
        'render_extended_presentation.mjs','verify_extended_documents.py','finalize_extended_release.py')]
    for source in sources:
        destination = RECORD/'source_snapshot'/source.relative_to(ROOT)
        destination.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(source,destination)
    write(RECORD/'preservation_verification.json',dict(historical_inventory_files_unchanged=preserved,
        local_document_links_checked=links,historical_pdf_ppt_and_videos_preserved=True))
    write(RECORD/'visual_review.json',dict(pdf_pages_reviewed=13,final_reimported_slides_reviewed=16,
        clipped_or_overlapping_content_observed=False,native_powerpoint_execution_tested=False,
        notes='Visual inspection of all final PDF and reimported PPTX pages; classroom rehearsal pending.'))
    records = [p for p in RECORD.rglob('*') if p.is_file() and p.name!='MANIFEST.json' and '__pycache__' not in p.parts]
    # Candidate and pre-final renders are temporary; retain final renders and build input.
    outputs = [p for p in OUT.rglob('*') if p.is_file() and
        (not (OUT/'build') in p.parents or 'final_slides' in p.parts or p.name=='report_data.json')]
    outputs.append(ROOT/'output/pdf/Constrained_Tree_Final_Report_20261210_extended.pdf')
    write(RECORD/'MANIFEST.json',dict(path_base='project root',files={
        p.relative_to(ROOT).as_posix():digest(p) for p in sorted(records+outputs)}))
    inventory = json.loads((ROOT/'deliverables/MANIFEST.json').read_text(encoding='utf-8'))
    inventory['sources'][(RECORD/'MANIFEST.json').relative_to(ROOT).as_posix()] = digest(RECORD/'MANIFEST.json')
    for p in [*outputs,ROOT/'deliverables/README.md']:
        inventory['outputs'][p.relative_to(ROOT).as_posix()] = digest(p)
    write(ROOT/'deliverables/MANIFEST.json',inventory)
    for entries in inventory.values():
        for relative, expected in entries.items():
            assert digest(ROOT/relative) == expected, relative
    print(json.dumps(dict(historical_inventory_preserved=preserved,local_document_links_checked=links,
        inventory_files=sum(map(len,inventory.values())),release_record_files=len(records+outputs))))


if __name__ == '__main__': main()
