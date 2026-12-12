from pathlib import Path
import zipfile
import pytest
from fastapi import HTTPException
from app.course_packages import validate_course_package

ROOT = Path(__file__).resolve().parents[2]


def test_all_seed_course_packages_validate():
    archives = sorted((ROOT / 'packages').glob('*.zip'))
    assert len(archives) == 8
    for archive in archives:
        parsed = validate_course_package(archive.read_bytes())
        manifest = parsed['manifest']
        assert len(parsed['lessons']) == 5
        assert manifest['course']['slug']
        assert parsed['private_payloads']
        assert parsed['checksum']


def test_public_course_content_does_not_contain_private_answers():
    for archive in (ROOT / 'packages').glob('*.zip'):
        parsed = validate_course_package(archive.read_bytes())
        text = str(parsed['public_manifest']) + ''.join(str(x['lesson']) for x in parsed['lessons'])
        assert 'correct_option_id' not in text
        assert 'expected_rows' not in text
        assert 'model_solution' not in text


def test_non_zip_is_rejected():
    with pytest.raises(HTTPException) as exc:
        validate_course_package(b'not a zip')
    assert exc.value.status_code == 400


def test_path_traversal_is_rejected():
    import io, json
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as archive:
        archive.writestr('../manifest.json', '{}')
        archive.writestr('manifest.json', '{}')
    with pytest.raises(HTTPException) as exc:
        validate_course_package(buf.getvalue())
    assert exc.value.status_code == 400


def test_archive_without_manifest_is_rejected():
    import io
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as archive:
        archive.writestr('README.md', 'empty')
    with pytest.raises(HTTPException) as exc:
        validate_course_package(buf.getvalue())
    assert exc.value.status_code == 400


def test_seeded_lesson_durations_are_within_reasonable_bounds():
    import json
    for archive in (ROOT / 'packages').glob('*.zip'):
        with zipfile.ZipFile(archive) as zf:
            manifest=json.loads(zf.read('manifest.json'))
            for module in manifest['modules']:
                for item in module['lessons']:
                    lesson=json.loads(zf.read(item['file']))
                    assert 5 <= lesson['estimated_minutes'] <= 180, (archive.name,lesson['lesson_id'],lesson['estimated_minutes'])


def test_published_package_version_rejects_changed_checksum(monkeypatch):
    import asyncio
    import app.main as main
    from fastapi import HTTPException
    parsed={
        'manifest':{'course':{'slug':'course-one','title':'Course','summary':'A sufficiently long course summary.','level':'intermediate'},'package_version':'1.0.0'},
        'public_manifest':{},'lessons':[],'private_payloads':[],'assets':[],'checksum':'new-checksum'
    }
    async def select(table, params):
        if table=='courses': return [{'id':'course-1','active_version_id':'version-1'}]
        if table=='course_versions': return [{'id':'version-1','status':'published','package_checksum':'old-checksum'}]
        raise AssertionError((table,params))
    monkeypatch.setattr(main,'validate_course_package',lambda *_:parsed)
    monkeypatch.setattr(main,'db_select',select)
    with pytest.raises(HTTPException) as exc:
        asyncio.run(main.import_validated_package('org-1','owner-1',b'zip',publish=True))
    assert exc.value.status_code==409
    assert 'package_version' in exc.value.detail


def test_manifest_durations_match_lessons_and_course_total():
    import json
    for archive in (ROOT / 'packages').glob('*.zip'):
        with zipfile.ZipFile(archive) as zf:
            manifest=json.loads(zf.read('manifest.json'))
            durations=[]
            for module in manifest['modules']:
                for item in module['lessons']:
                    lesson=json.loads(zf.read(item['file']))
                    assert item['estimated_minutes'] == lesson['estimated_minutes']
                    durations.append(lesson['estimated_minutes'])
            assert manifest['course']['estimated_minutes'] == sum(durations)
            assert 5 <= min(durations) <= max(durations) <= 180


def test_matching_and_ordering_course_blocks_have_protected_answer_keys():
    found={'matching':False,'ordering':False}
    for archive in (ROOT / 'packages').glob('*.zip'):
        parsed=validate_course_package(archive.read_bytes())
        private={x['id']:x for x in parsed['private_payloads']}
        for record in parsed['lessons']:
            for block in record['lesson']['blocks']:
                if block['type'] in found:
                    found[block['type']]=True
                    protected=private[block['assessment_ref']]['data']
                    assert protected.get('kind')==block['type']
                    if block['type']=='matching':
                        left={x['id'] for x in block['payload']['pairs']}
                        right={x['id'] for x in block['payload']['right_options']}
                        assert set(protected['correct_pairs'])==left
                        assert set(protected['correct_pairs'].values()).issubset(right)
                    else:
                        item_ids={x['id'] for x in block['payload']['items']}
                        assert set(protected['correct_order_ids'])==item_ids
    assert all(found.values())


def test_sql_lab_dataset_reference_matches_manifest_asset_key():
    for archive in (ROOT / 'packages').glob('*.zip'):
        parsed=validate_course_package(archive.read_bytes())
        if parsed['manifest']['course']['slug']!='sql':
            continue
        asset_ids={a['id'] for a in parsed['manifest']['assets']}
        for record in parsed['lessons']:
            for block in record['lesson']['blocks']:
                if block['type']=='sql_lab':
                    assert block['payload']['dataset_id'] in asset_ids
                    assert block['grader_ref'] in {p['id'] for p in parsed['private_payloads']}


def test_supabase_assessment_kind_constraint_supports_all_checkpoint_types():
    migration=(ROOT/'supabase'/'migrations'/'0001_platform_core.sql').read_text(encoding='utf-8')
    assert "'matching','ordering'" in migration
    assert "'sql_result','bpmn_validator','model_solution','final_exam'" in migration
