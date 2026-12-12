import pytest
import json
from fastapi import HTTPException
import app.main as main


@pytest.mark.asyncio
async def test_second_lesson_is_locked_until_previous_lesson_is_completed(monkeypatch):
    async def select(table, params):
        if table == 'course_lessons':
            if params.get('lesson_key') == 'eq.lesson-2':
                return [{'id':'l2','course_version_id':'v1','module_id':'m1','lesson_key':'lesson-2','title':'Second','sort_order':2,'estimated_minutes':20,'learning_outcomes':[],'lesson_content':{'blocks':[]}}]
            if params.get('sort_order') == 'lt.2':
                return [{'lesson_key':'lesson-1'}]
        if table == 'course_modules':
            return [{'id':'m1','sort_order':1}]
        if table == 'lesson_progress':
            return []
        raise AssertionError((table, params))
    monkeypatch.setattr(main, 'db_select', select)
    with pytest.raises(HTTPException) as exc:
        await main.find_lesson('v1','lesson-2','student-1')
    assert exc.value.status_code == 403
    assert exc.value.detail['required_lesson_key'] == 'lesson-1'


@pytest.mark.asyncio
async def test_second_lesson_unlocks_after_previous_lesson_completion(monkeypatch):
    async def select(table, params):
        if table == 'course_lessons':
            if params.get('lesson_key') == 'eq.lesson-2':
                return [{'id':'l2','course_version_id':'v1','module_id':'m1','lesson_key':'lesson-2','title':'Second','sort_order':2,'estimated_minutes':20,'learning_outcomes':[],'lesson_content':{'blocks':[]}}]
            if params.get('sort_order') == 'lt.2':
                return [{'lesson_key':'lesson-1'}]
        if table == 'course_modules':
            return [{'id':'m1','sort_order':1}]
        if table == 'lesson_progress':
            return [{'id':'progress-1'}]
        raise AssertionError((table, params))
    monkeypatch.setattr(main, 'db_select', select)
    lesson = await main.find_lesson('v1','lesson-2','student-1')
    assert lesson['lesson_key'] == 'lesson-2'


@pytest.mark.asyncio
async def test_accepting_invitation_enrolls_student_in_published_courses(monkeypatch):
    inserted=[]
    async def select(table, params):
        if table == 'courses':
            return [{'id':'course-1','active_version_id':'version-1'}]
        if table == 'course_versions':
            return [{'id':'version-1','status':'published'}]
        if table == 'enrollments':
            return []
        raise AssertionError(table)
    async def insert(table, data):
        inserted.append((table, data))
        return [{'id':'enrollment-1'}]
    monkeypatch.setattr(main, 'db_select', select)
    monkeypatch.setattr(main, 'db_insert', insert)
    await main.ensure_active_enrollments('org-1','student-1')
    assert inserted == [('enrollments', {
        'organization_id':'org-1','course_id':'course-1','course_version_id':'version-1',
        'user_id':'student-1','status':'active'
    })]


@pytest.mark.asyncio
async def test_multi_select_checkpoint_is_checked_against_protected_answer(monkeypatch):
    inserted=[]
    async def membership(_user, roles=None):
        return {'organization_id':'org-1','role':'student'}, {}, {}
    async def find(_version, _lesson, _user):
        return {'lesson_key':'lesson-1','lesson_content':{'blocks':[{
            'id':'checkpoint-1','type':'multi_select','assessment_ref':'assessment-1','payload':{'prompt':'Select all correct','options':[{'id':'a'},{'id':'b'},{'id':'c'}]}
        }]}}
    async def select(table, params):
        if table == 'course_assessments':
            return [{'protected_data':{'correct_option_ids':['a','c'],'explanation':'Both conditions must hold.'}}]
        if table == 'block_progress':
            return []
        raise AssertionError(table)
    async def insert(table, data):
        inserted.append((table,data))
        return [{'id':'row-1'}]
    async def award(*args, **kwargs):
        return None
    monkeypatch.setattr(main, 'require_version_access', membership)
    monkeypatch.setattr(main, 'find_lesson', find)
    monkeypatch.setattr(main, 'db_select', select)
    monkeypatch.setattr(main, 'db_insert', insert)
    monkeypatch.setattr(main, 'award_xp', award)
    response = await main.submit_checkpoint(
        main.CheckpointBody(course_version_id='v1',lesson_key='lesson-1',block_id='checkpoint-1',selected_option_ids=['c','a','a']),
        {'id':'student-1'}
    )
    assert response['correct'] is True
    assert response['correct_option_ids'] == ['a','c']
    saved = next(data for table,data in inserted if table == 'checkpoint_attempts')
    assert saved['selected_option_id'] == '["a", "c"]'


@pytest.mark.asyncio
async def test_xp_award_uses_atomic_idempotent_insert(monkeypatch):
    calls=[]
    async def request(method, path, **kwargs):
        calls.append((method,path,kwargs))
        return None
    monkeypatch.setattr(main.gateway, 'request', request)
    await main.award_xp('user-1','org-1','event-1','checkpoint_passed',5,{'lesson':'l1'})
    assert len(calls) == 1
    method, path, kwargs = calls[0]
    assert (method,path) == ('POST','xp_ledger')
    assert kwargs['params']['on_conflict'] == 'user_id,event_key'
    assert kwargs['prefer'] == 'resolution=ignore-duplicates,return=minimal'


@pytest.mark.asyncio
async def test_invitation_is_not_marked_accepted_until_enrollment_succeeds(monkeypatch):
    patches=[]
    async def select(table, params):
        if table == 'invitations':
            return [{'id':'invite-1','organization_id':'org-1','user_id':'student-1','email':'student@example.com','expires_at':'2099-01-01T00:00:00+00:00','status':'pending'}]
        if table == 'organization_memberships':
            return [{'id':'membership-1','status':'pending'}]
        raise AssertionError((table, params))
    async def patch(table, params, data):
        patches.append((table, data.copy()))
        return [{'id':'row-1'}]
    calls={'count':0}
    async def enroll(_org, _user):
        calls['count']+=1
        if calls['count']==1:
            raise RuntimeError('transient enrollment failure')
    monkeypatch.setattr(main, 'db_select', select)
    monkeypatch.setattr(main, 'db_patch', patch)
    monkeypatch.setattr(main, 'ensure_active_enrollments', enroll)
    user={'id':'student-1','email':'student@example.com','email_confirmed_at':'2098-01-01T00:00:00Z'}
    with pytest.raises(RuntimeError):
        await main.accept_pending_invitations(user)
    assert not any(table=='invitations' and data.get('status')=='accepted' for table,data in patches)
    await main.accept_pending_invitations(user)
    assert any(table=='invitations' and data.get('status')=='accepted' for table,data in patches)


@pytest.mark.asyncio
async def test_owner_progress_api_does_not_query_or_expose_private_draft_counts(monkeypatch):
    async def owner(_user):
        return {'organization_id':'org-1','role':'owner'}
    seen_practice_params=[]
    async def select(table, params):
        if table=='organization_memberships':
            return [{'id':'m1','role':'student','status':'active'}]
        if table=='courses':
            return [{'id':'c1','slug':'requirements','title':'Requirements','active_version_id':'v1'}]
        if table=='course_lessons':
            return [{'lesson_key':'lesson-1','title':'Lesson'}]
        if table=='lesson_progress':
            return []
        if table=='practice_submissions':
            seen_practice_params.append(params)
            return []
        if table=='course_exam_attempts':
            assert params.get('course_version_id')=='eq.v1'
            return []
        raise AssertionError((table,params))
    monkeypatch.setattr(main,'require_owner',owner)
    monkeypatch.setattr(main,'db_select',select)
    result=await main.admin_student_progress('student-1', {'id':'owner-1'})
    assert 'practice_drafts' not in result['courses'][0]
    assert seen_practice_params[0]['status']=='in.(submitted,reviewed,changes_requested)'


def test_supabase_migration_enables_rls_for_invitation_records():
    from pathlib import Path
    migration=Path(__file__).resolve().parents[2]/'supabase'/'migrations'/'0001_platform_core.sql'
    sql=migration.read_text(encoding='utf-8')
    assert "'invitations'" in sql.split('FOREACH t IN ARRAY ARRAY[',1)[1].split('] LOOP',1)[0]
    assert 'create policy invitations_admin_select' in sql


def test_seeded_practice_blocks_have_model_solutions():
    from pathlib import Path
    import json, zipfile
    root=Path(__file__).resolve().parents[2]/'packages'
    for archive in root.glob('*.zip'):
        with zipfile.ZipFile(archive) as zf:
            manifest=json.loads(zf.read('manifest.json'))
            private_ids={resource['id'] for resource in manifest.get('private_resources',[])}
            for module in manifest['modules']:
                for item in module['lessons']:
                    lesson=json.loads(zf.read(item['file']))
                    for block in lesson['blocks']:
                        if block['type']=='practice_submission':
                            ref=block.get('solution_ref') or f"{lesson['lesson_id']}-model-solution"
                            assert ref in private_ids, (archive.name,lesson['lesson_id'],ref)


@pytest.mark.asyncio
async def test_matching_checkpoint_is_checked_against_protected_pairs(monkeypatch):
    inserted=[]
    async def membership(_user, roles=None):
        return {'organization_id':'org-1','role':'student'}, {}, {}
    async def find(_version, _lesson, _user):
        return {'lesson_key':'lesson-1','lesson_content':{'blocks':[{
            'id':'match-1','type':'matching','assessment_ref':'assessment-match',
            'payload':{'prompt':'Match terms','pairs':[{'id':'ba','label':'BA'},{'id':'sa','label':'SA'}],
                       'right_options':[{'id':'requirements','text':'Requirements'},{'id':'architecture','text':'Architecture'}]}
        }]}}
    async def select(table, params):
        if table == 'course_assessments':
            return [{'protected_data':{'correct_pairs':{'ba':'requirements','sa':'architecture'},'explanation':'Roles differ by focus.'}}]
        if table == 'block_progress': return []
        raise AssertionError(table)
    async def insert(table, data):
        inserted.append((table,data)); return [{'id':'row-1'}]
    async def award(*args, **kwargs): return None
    monkeypatch.setattr(main,'require_version_access',membership)
    monkeypatch.setattr(main,'find_lesson',find)
    monkeypatch.setattr(main,'db_select',select)
    monkeypatch.setattr(main,'db_insert',insert)
    monkeypatch.setattr(main,'award_xp',award)
    response=await main.submit_checkpoint(
        main.CheckpointBody(course_version_id='v1',lesson_key='lesson-1',block_id='match-1',matching_pairs={'ba':'requirements','sa':'architecture'}),
        {'id':'student-1'}
    )
    assert response['correct'] is True
    assert response['correct_pairs']=={'ba':'requirements','sa':'architecture'}
    saved=next(data for table,data in inserted if table=='checkpoint_attempts')
    assert saved['selected_option_id']=='{"ba": "requirements", "sa": "architecture"}'


@pytest.mark.asyncio
async def test_matching_checkpoint_rejects_missing_pairs(monkeypatch):
    async def membership(_user, roles=None):
        return {'organization_id':'org-1','role':'student'}, {}, {}
    async def find(_version, _lesson, _user):
        return {'lesson_key':'lesson-1','lesson_content':{'blocks':[{
            'id':'match-1','type':'matching','assessment_ref':'assessment-match',
            'payload':{'pairs':[{'id':'a'},{'id':'b'}],'right_options':[{'id':'x'},{'id':'y'}]}
        }]}}
    async def select(table, params):
        if table=='course_assessments': return [{'protected_data':{'correct_pairs':{'a':'x','b':'y'}}}]
        raise AssertionError(table)
    monkeypatch.setattr(main,'require_version_access',membership)
    monkeypatch.setattr(main,'find_lesson',find)
    monkeypatch.setattr(main,'db_select',select)
    with pytest.raises(HTTPException) as exc:
        await main.submit_checkpoint(
            main.CheckpointBody(course_version_id='v1',lesson_key='lesson-1',block_id='match-1',matching_pairs={'a':'x'}),
            {'id':'student-1'}
        )
    assert exc.value.status_code==400


@pytest.mark.asyncio
async def test_ordering_checkpoint_is_checked_against_protected_sequence(monkeypatch):
    inserted=[]
    async def membership(_user, roles=None):
        return {'organization_id':'org-1','role':'student'}, {}, {}
    async def find(_version, _lesson, _user):
        return {'lesson_key':'lesson-1','lesson_content':{'blocks':[{
            'id':'order-1','type':'ordering','assessment_ref':'assessment-order',
            'payload':{'items':[{'id':'discover'},{'id':'model'},{'id':'validate'}]}
        }]}}
    async def select(table, params):
        if table=='course_assessments': return [{'protected_data':{'correct_order_ids':['discover','model','validate'],'explanation':'Follow the analysis workflow.'}}]
        if table=='block_progress': return []
        raise AssertionError(table)
    async def insert(table, data):
        inserted.append((table,data)); return [{'id':'row-1'}]
    async def award(*args, **kwargs): return None
    monkeypatch.setattr(main,'require_version_access',membership)
    monkeypatch.setattr(main,'find_lesson',find)
    monkeypatch.setattr(main,'db_select',select)
    monkeypatch.setattr(main,'db_insert',insert)
    monkeypatch.setattr(main,'award_xp',award)
    response=await main.submit_checkpoint(
        main.CheckpointBody(course_version_id='v1',lesson_key='lesson-1',block_id='order-1',ordered_item_ids=['discover','model','validate']),
        {'id':'student-1'}
    )
    assert response['correct'] is True
    assert response['correct_order_ids']==['discover','model','validate']
    saved=next(data for table,data in inserted if table=='checkpoint_attempts')
    assert saved['selected_option_id']=='["discover", "model", "validate"]'


def test_plain_learning_blocks_include_layout_content_types():
    from pathlib import Path
    source=(Path(__file__).resolve().parents[1]/'app'/'main.py').read_text(encoding='utf-8')
    assert "'heading','callout'" in source
    assert "'accordion','tabs'" in source


@pytest.mark.asyncio
async def test_matching_checkpoint_is_checked_against_protected_pairs(monkeypatch):
    inserted=[]
    async def membership(_user, roles=None):
        return {'organization_id':'org-1','role':'student'}, {}, {}
    async def find(_version, _lesson, _user):
        return {'lesson_key':'lesson-1','lesson_content':{'blocks':[{'id':'match-1','type':'matching','assessment_ref':'assessment-match','payload':{'pairs':[{'id':'ba'},{'id':'sa'}],'right_options':[{'id':'req'},{'id':'arch'}]}}]}}
    async def select(table, params):
        if table=='course_assessments': return [{'protected_data':{'correct_pairs':{'ba':'req','sa':'arch'},'explanation':'Roles differ by focus.'}}]
        if table=='block_progress': return []
        raise AssertionError(table)
    async def insert(table, data):
        inserted.append((table,data)); return [{'id':'row-1'}]
    async def award(*args, **kwargs): return None
    monkeypatch.setattr(main,'require_version_access',membership); monkeypatch.setattr(main,'find_lesson',find)
    monkeypatch.setattr(main,'db_select',select); monkeypatch.setattr(main,'db_insert',insert); monkeypatch.setattr(main,'award_xp',award)
    response=await main.submit_checkpoint(main.CheckpointBody(course_version_id='v1',lesson_key='lesson-1',block_id='match-1',matching_pairs={'ba':'req','sa':'arch'}),{'id':'student-1'})
    assert response['correct'] is True and response['correct_pairs']=={'ba':'req','sa':'arch'}
    saved=next(data for table,data in inserted if table=='checkpoint_attempts')
    assert json.loads(saved['selected_option_id'])=={'ba':'req','sa':'arch'}


@pytest.mark.asyncio
async def test_matching_checkpoint_rejects_missing_pairs(monkeypatch):
    async def membership(_user, roles=None): return {'organization_id':'org-1','role':'student'}, {}, {}
    async def find(_version, _lesson, _user):
        return {'lesson_key':'lesson-1','lesson_content':{'blocks':[{'id':'match-1','type':'matching','assessment_ref':'assessment-match','payload':{'pairs':[{'id':'a'},{'id':'b'}],'right_options':[{'id':'x'},{'id':'y'}]}}]}}
    async def select(table, params):
        if table=='course_assessments': return [{'protected_data':{'correct_pairs':{'a':'x','b':'y'}}}]
        raise AssertionError(table)
    monkeypatch.setattr(main,'require_version_access',membership); monkeypatch.setattr(main,'find_lesson',find); monkeypatch.setattr(main,'db_select',select)
    with pytest.raises(HTTPException) as exc:
        await main.submit_checkpoint(main.CheckpointBody(course_version_id='v1',lesson_key='lesson-1',block_id='match-1',matching_pairs={'a':'x'}),{'id':'student-1'})
    assert exc.value.status_code==400


@pytest.mark.asyncio
async def test_ordering_checkpoint_is_checked_against_protected_sequence(monkeypatch):
    inserted=[]
    async def membership(_user, roles=None): return {'organization_id':'org-1','role':'student'}, {}, {}
    async def find(_version, _lesson, _user):
        return {'lesson_key':'lesson-1','lesson_content':{'blocks':[{'id':'order-1','type':'ordering','assessment_ref':'assessment-order','payload':{'items':[{'id':'discover'},{'id':'model'},{'id':'validate'}]}}]}}
    async def select(table, params):
        if table=='course_assessments': return [{'protected_data':{'correct_order_ids':['discover','model','validate'],'explanation':'Follow the analysis workflow.'}}]
        if table=='block_progress': return []
        raise AssertionError(table)
    async def insert(table, data): inserted.append((table,data)); return [{'id':'row-1'}]
    async def award(*args, **kwargs): return None
    monkeypatch.setattr(main,'require_version_access',membership); monkeypatch.setattr(main,'find_lesson',find)
    monkeypatch.setattr(main,'db_select',select); monkeypatch.setattr(main,'db_insert',insert); monkeypatch.setattr(main,'award_xp',award)
    response=await main.submit_checkpoint(main.CheckpointBody(course_version_id='v1',lesson_key='lesson-1',block_id='order-1',ordered_item_ids=['discover','model','validate']),{'id':'student-1'})
    assert response['correct'] is True and response['correct_order_ids']==['discover','model','validate']
    saved=next(data for table,data in inserted if table=='checkpoint_attempts')
    assert json.loads(saved['selected_option_id'])==['discover','model','validate']


def test_plain_learning_blocks_include_layout_content_types():
    from pathlib import Path
    source=(Path(__file__).resolve().parents[1]/'app'/'main.py').read_text(encoding='utf-8')
    assert "'heading','callout'" in source and "'accordion','tabs'" in source
