"""Freeze the reviewed release and extend the existing deliverable inventory."""
import hashlib
import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[2]
RECORD = ROOT/'run_outputs/release_20261210'
OUT = ROOT/'deliverables/release_20261210'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, data):
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def main():
    inventory_path = ROOT/'deliverables/MANIFEST.json'
    inventory = json.loads(inventory_path.read_text(encoding='utf-8'))
    previous = RECORD/'deliverables_manifest_before.json'
    if not previous.exists():
        shutil.copyfile(inventory_path,previous)
    baseline = json.loads(previous.read_text(encoding='utf-8'))
    unchanged = 0
    for section in ('sources','outputs'):
        for relative,digest in baseline[section].items():
            if relative == 'deliverables/README.md':
                continue
            assert sha(ROOT/relative) == digest, relative
            unchanged += 1
    docs = json.loads((RECORD/'documents_verification.json').read_text(encoding='utf-8'))
    assert docs['pdf_sha256'] == sha(ROOT/'output/pdf/Constrained_Tree_Final_Report_20261210.pdf')
    assert docs['pptx_sha256'] == sha(OUT/'Constrained_Tree_Final.pptx')
    media = json.loads((RECORD/'media_verification.json').read_text(encoding='utf-8'))
    assert len(media) == 2 and sum(r['method_position_checks'] for r in media) == 2046
    source_files = [*sorted((ROOT/'code/cg_tree').glob('*.py')),
                    *sorted((ROOT/'code/tests').glob('*.py'))]
    for name in ('build_report.py','build_presentation.mjs','render_presentation.mjs',
                 'verify_release_documents.py','verify_release_viewer.py','verify_smooth_media.py',
                 'finalize_release_record.py'):
        source_files.append(ROOT/'code/scripts'/name)
    for name in ('start_clean_demo.cmd','start_presentation_viewer.cmd','start_foliage_viewer.cmd',
                 'start_width_viewer.cmd','code/environment.yml','code/requirements.txt'):
        source_files.append(ROOT/name)
    for source in source_files:
        target = RECORD/'source'/source.relative_to(ROOT)
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(source,target)
    write_json(RECORD/'historical_files_verification.json',dict(unchanged_historical_files=unchanged,
        updated_inventory_documents=['deliverables/README.md'],original_pdf_ppt_videos_preserved=True))
    outputs = [p for p in OUT.rglob('*') if p.is_file() and 'build' not in p.relative_to(OUT).parts]
    outputs += [OUT/'build/report_data.json',ROOT/'output/pdf/Constrained_Tree_Final_Report_20261210.pdf']
    outputs += sorted((OUT/'build/final_slides').glob('*.png'))
    record_files = [p for p in RECORD.rglob('*') if p.is_file() and p.name != 'MANIFEST.json']
    files = outputs + record_files
    files += [ROOT/p for p in ('DEVELOPMENT_PLAN.md','EXPERIMENT_LOG.md','code/README.md',
                              'code/DEMO.md','deliverables/README.md')]
    manifest = dict(path_base='project root',files={p.relative_to(ROOT).as_posix():sha(p) for p in sorted(set(files))})
    write_json(RECORD/'MANIFEST.json',manifest)
    inventory['outputs']['deliverables/README.md'] = sha(ROOT/'deliverables/README.md')
    inventory['outputs'].update({p.relative_to(ROOT).as_posix():sha(p) for p in outputs})
    inventory['sources']['run_outputs/release_20261210/MANIFEST.json'] = sha(RECORD/'MANIFEST.json')
    write_json(inventory_path,inventory)
    for values in inventory.values():
        for relative,digest in values.items():
            assert sha(ROOT/relative) == digest,relative
    print(json.dumps(dict(historical_files_unchanged=unchanged,release_files_recorded=len(manifest['files']),
                         inventory_files_verified=sum(map(len,inventory.values())))))


if __name__ == '__main__':
    main()
