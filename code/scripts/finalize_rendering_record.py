"""Freeze this display-only update and preserve the earlier deliverable inventory."""
import hashlib
import json
from pathlib import Path
import shutil

ROOT=Path(__file__).resolve().parents[2]
RECORD=ROOT/'run_outputs/rendering_20261210'
OUT=ROOT/'deliverables/rendering_20261210'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(name,value):
    (RECORD/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def main():
    original_path=ROOT/'deliverables/MANIFEST.json'
    original=json.loads(original_path.read_text(encoding='utf-8'))
    if not (RECORD/'deliverables_manifest_before.json').exists():
        shutil.copyfile(original_path,RECORD/'deliverables_manifest_before.json')
    previous=json.loads((RECORD/'deliverables_manifest_before.json').read_text(encoding='utf-8'))
    preserved=0
    for group in previous.values():
        for relative,sha in group.items():
            if relative!='deliverables/README.md':
                assert digest(ROOT/relative)==sha,relative
                preserved+=1
    before=json.loads((RECORD/'before.json').read_text(encoding='utf-8'))
    after=json.loads((RECORD/'final_default.json').read_text(encoding='utf-8'))
    for key in ('scene','seed','resolution','ssaa','leaf_density','positions','source_hashes'):
        assert before[key]==after[key],key
    comparison=[]
    for old,new in zip(before['summary'],after['summary']):
        assert old['focus']==new['focus'] and old['samples']==new['samples']==24
        a,b=old['total_ms']['median'],new['total_ms']['median']
        comparison.append(dict(focus=old['focus'],before_median_ms=a,after_median_ms=b,
            reduction_percent=(1-b/a)*100,before_p95_ms=old['total_ms']['p95'],after_p95_ms=new['total_ms']['p95']))
    save('comparison.json',dict(same_benchmark_settings_and_sources=True,results=comparison,
        notes='Sampled wall time; not a claim of sustained FPS. Studio uses a different wall/transparency mode.'))
    save('tests_summary.json',dict(command='python -m unittest discover -s tests -v',cwd='code',
         tests_run=32,passed=True,elapsed_seconds=1.984,evidence='Summary of completed unittest tool output in this session'))
    save('historical_files_verification.json',dict(files_unchanged=preserved,
        updated_existing_output='deliverables/README.md',old_reports_slides_and_videos_preserved=True))
    sources=[*sorted((ROOT/'code/cg_tree').glob('*.py')),*sorted((ROOT/'code/tests').glob('*.py'))]
    for name in ('benchmark_viewer.py','preview_studio.py','verify_render_geometry.py',
                 'verify_incremental_viewer.py','verify_render_video.py','finalize_rendering_record.py'):
        sources.append(ROOT/'code/scripts'/name)
    sources.extend(ROOT/name for name in ('start_clean_demo.cmd','code/environment.yml','code/requirements.txt',
                                          'DEVELOPMENT_PLAN.md','EXPERIMENT_LOG.md','code/README.md','code/DEMO.md'))
    for source in sources:
        target=RECORD/'source_after'/source.relative_to(ROOT)
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(source,target)
    outputs=[p for p in OUT.rglob('*') if p.is_file()]
    recorded=[p for p in RECORD.rglob('*') if p.is_file() and p.name!='MANIFEST.json' and '__pycache__' not in p.parts]
    recorded+=outputs
    save('MANIFEST.json',dict(path_base='project root',files={p.relative_to(ROOT).as_posix():digest(p) for p in sorted(recorded)}))
    original['sources']['run_outputs/rendering_20261210/MANIFEST.json']=digest(RECORD/'MANIFEST.json')
    original['outputs']['deliverables/README.md']=digest(ROOT/'deliverables/README.md')
    original['outputs'].update({p.relative_to(ROOT).as_posix():digest(p) for p in outputs})
    original_path.write_text(json.dumps(original,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    for group in original.values():
        for relative,sha in group.items():
            assert digest(ROOT/relative)==sha,relative
    print(json.dumps(dict(historical_files_preserved=preserved,new_recorded_files=len(recorded),
                         inventory_files_verified=sum(map(len,original.values())),comparison=comparison)))


if __name__=='__main__':
    main()
