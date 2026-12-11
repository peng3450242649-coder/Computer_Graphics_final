"""Freeze Q/R evidence and extend the existing deliverable inventory."""
import hashlib
import json
from pathlib import Path
import re
import shutil

ROOT=Path(__file__).resolve().parents[2]
STUDY=ROOT/'run_outputs/asymmetric_20261210'
RECORD=ROOT/'run_outputs/tour_20261210'
OUT=ROOT/'deliverables/tour_20261210'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, data):
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def main():
    previous=json.loads((RECORD/'deliverables_manifest_before.json').read_text(encoding='utf-8'))
    preserved=0
    for entries in previous.values():
        for relative,sha in entries.items():
            if relative=='deliverables/README.md': continue
            assert digest(ROOT/relative)==sha,relative
            preserved+=1
    before=json.loads((ROOT/'run_outputs/rendering_20261210/before.json').read_text())
    for relative,sha in before['source_hashes'].items():
        assert digest(ROOT/relative)==sha,relative
    sources=[*sorted((ROOT/'code/cg_tree').glob('*.py')),*sorted((ROOT/'code/tests').glob('*.py'))]
    sources += [ROOT/'code/scripts'/name for name in (
        'verify_asymmetric.py','preview_asymmetric.py','verify_demo_tour.py','verify_tour_realtime.py',
        'export_demo_tour.py','verify_tour_media.py','finalize_asymmetric_tour.py')]
    sources += [ROOT/name for name in ('ASYMMETRIC_PROTOCOL.md','DEVELOPMENT_PLAN.md','EXPERIMENT_LOG.md',
        'start_guided_demo.cmd','start_asymmetric_viewer.cmd','code/README.md','code/DEMO.md','code/environment.yml','code/requirements.txt')]
    for source in sources:
        destination=RECORD/'source_snapshot'/source.relative_to(ROOT)
        destination.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(source,destination)
    documents=[ROOT/name for name in ('DEVELOPMENT_PLAN.md','EXPERIMENT_LOG.md','ASYMMETRIC_PROTOCOL.md',
        'code/README.md','code/DEMO.md','deliverables/README.md','deliverables/tour_20261210/README.md',
        'run_outputs/asymmetric_20261210/REPORT.md')]
    links=0
    for doc in documents:
        for link in re.findall(r'\]\(([^)]+)\)',doc.read_text(encoding='utf-8')):
            if '://' in link or link.startswith('#'): continue
            assert (doc.parent/link.split('#')[0]).exists(),(str(doc),link)
            links+=1
    write(RECORD/'preservation_verification.json',dict(historical_inventory_files_unchanged=preserved,
        historical_experiment_files_unchanged=len(before['source_hashes']),local_document_links_checked=links,
        historical_pdf_ppt_and_videos_preserved=True))
    write(RECORD/'visual_review.json',dict(reviewed=True,
        video_decoded_frames=['stage1.png','stage2.png','stage3.png','stage4.png','stage5.png','stage6.png'],
        tour_stages=6,small_window=True,free_view_after_decision=True,
        asymmetric_layout_plot=True,asymmetric_opengl_views=3,
        notes='Manual visual inspection of generated screenshot files in this session; not a native PowerPoint rehearsal.'))
    for directory in (STUDY,RECORD):
        files=[p for p in directory.rglob('*') if p.is_file() and p.name!='MANIFEST.json' and '__pycache__' not in p.parts]
        if directory==RECORD: files.extend(p for p in OUT.rglob('*') if p.is_file())
        write(directory/'MANIFEST.json',dict(path_base='project root',files={p.relative_to(ROOT).as_posix():digest(p) for p in sorted(files)}))
    inventory=json.loads((ROOT/'deliverables/MANIFEST.json').read_text(encoding='utf-8'))
    for path in (STUDY/'MANIFEST.json',RECORD/'MANIFEST.json',ROOT/'ASYMMETRIC_PROTOCOL.md'):
        inventory['sources'][path.relative_to(ROOT).as_posix()]=digest(path)
    outputs=[p for p in OUT.rglob('*') if p.is_file()]
    outputs += [ROOT/'deliverables/README.md',STUDY/'REPORT.md',ROOT/'start_guided_demo.cmd',ROOT/'start_asymmetric_viewer.cmd']
    inventory['outputs'].update({p.relative_to(ROOT).as_posix():digest(p) for p in outputs})
    write(ROOT/'deliverables/MANIFEST.json',inventory)
    for entries in inventory.values():
        for relative,sha in entries.items(): assert digest(ROOT/relative)==sha,relative
    print(json.dumps(dict(historical_inventory_preserved=preserved,
        old_experiment_files_preserved=len(before['source_hashes']),document_links_checked=links,
        final_inventory_files=sum(map(len,inventory.values())))))


if __name__=='__main__': main()
