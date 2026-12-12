import asyncio
import pytest
from fastapi import HTTPException


def _base_block(block_type='practice_submission'):
    return {
        'id': 'practice-1',
        'type': block_type,
        'payload': {
            'minimum_characters': 40,
            'rubric': ['Критерий один', 'Критерий два'],
        },
    }


def _patch_practice(monkeypatch, main, block, existing_rows):
    async def require_version_access(*args, **kwargs):
        return ({'organization_id': 'org-1'}, {}, {})
    async def find_lesson(*args, **kwargs):
        return {'lesson_key': 'lesson-1'}
    async def db_select(*args, **kwargs):
        return existing_rows
    monkeypatch.setattr(main, 'require_version_access', require_version_access)
    monkeypatch.setattr(main, 'find_lesson', find_lesson)
    monkeypatch.setattr(main, 'find_block', lambda *_: block)
    monkeypatch.setattr(main, 'db_select', db_select)


def test_practice_submission_requires_all_self_review_criteria(monkeypatch):
    import app.main as main
    from app.main import PracticeBody
    _patch_practice(monkeypatch, main, _base_block(), [])
    body=PracticeBody(
        course_version_id='version-1', lesson_key='lesson-1', block_id='practice-1',
        content='A sufficiently long practical answer that exceeds the minimum length.',
        submit=True, self_review={'0': True}
    )
    with pytest.raises(HTTPException) as exc:
        asyncio.run(main.save_practice(body, {'id':'student-1'}))
    assert exc.value.status_code == 400
    assert 'missing_criteria' in str(exc.value.detail)


def test_practice_submission_uses_course_specific_minimum_length(monkeypatch):
    import app.main as main
    from app.main import PracticeBody
    _patch_practice(monkeypatch, main, _base_block(), [])
    body=PracticeBody(
        course_version_id='version-1', lesson_key='lesson-1', block_id='practice-1',
        content='Too short answer.', submit=True, self_review={'0': True,'1':True}
    )
    with pytest.raises(HTTPException) as exc:
        asyncio.run(main.save_practice(body, {'id':'student-1'}))
    assert exc.value.status_code == 400
    assert '40 символов' in str(exc.value.detail)


def test_submitted_practice_is_immutable_but_idempotent_retry_is_allowed(monkeypatch):
    import app.main as main
    from app.main import PracticeBody
    content='A complete and sufficiently long practical submission with all requirements.'
    checked={'0': True, '1': True}
    rows=[{'id':'submission-1','status':'submitted','submission_text':content,'self_review':checked}]
    _patch_practice(monkeypatch, main, _base_block(), rows)
    body=PracticeBody(
        course_version_id='version-1', lesson_key='lesson-1', block_id='practice-1',
        content=content, submit=True, self_review=checked
    )
    result=asyncio.run(main.save_practice(body, {'id':'student-1'}))
    assert result['already_submitted'] is True
    assert result['submission_id']=='submission-1'


def test_submitted_practice_cannot_be_reopened_as_draft(monkeypatch):
    import app.main as main
    from app.main import PracticeBody
    rows=[{'id':'submission-1','status':'submitted','submission_text':'Existing long submission text.','self_review':{'0':True,'1':True}}]
    _patch_practice(monkeypatch, main, _base_block(), rows)
    body=PracticeBody(
        course_version_id='version-1', lesson_key='lesson-1', block_id='practice-1',
        content='Edited answer should not overwrite a sent assignment.', submit=False, self_review={}
    )
    with pytest.raises(HTTPException) as exc:
        asyncio.run(main.save_practice(body, {'id':'student-1'}))
    assert exc.value.status_code == 409


def test_bpmn_validator_checks_actual_flow_references():
    import app.main as main
    xml='''<?xml version="1.0"?>
    <bpmn:definitions xmlns:bpmn="http://www.omg.org/spec/BPMN/20100524/MODEL">
      <bpmn:process id="p1">
        <bpmn:startEvent id="start"/>
        <bpmn:task id="task"/>
        <bpmn:endEvent id="end"/>
        <bpmn:sequenceFlow id="flow1" sourceRef="start" targetRef="task"/>
        <bpmn:sequenceFlow id="flow2" sourceRef="task" targetRef="end"/>
      </bpmn:process>
    </bpmn:definitions>'''
    counts,findings,passed=main.validate_bpmn_document(xml,['task'],2)
    assert passed is True
    assert counts['sequenceFlow']==2
    assert 'Структурная проверка пройдена' in findings[0]


def test_bpmn_validator_rejects_dangling_flow_reference():
    import app.main as main
    xml='''<bpmn:definitions xmlns:bpmn="http://www.omg.org/spec/BPMN/20100524/MODEL">
      <bpmn:process id="p1">
        <bpmn:startEvent id="start"/>
        <bpmn:task id="task"/>
        <bpmn:endEvent id="end"/>
        <bpmn:sequenceFlow id="flow1" sourceRef="start" targetRef="missing"/>
        <bpmn:sequenceFlow id="flow2" sourceRef="task" targetRef="end"/>
      </bpmn:process>
    </bpmn:definitions>'''
    _,findings,passed=main.validate_bpmn_document(xml,['task'],2)
    assert passed is False
    assert any('targetRef' in x for x in findings)


def test_bpmn_validator_rejects_start_event_with_incoming_flow():
    import app.main as main
    xml='''<bpmn:definitions xmlns:bpmn="http://www.omg.org/spec/BPMN/20100524/MODEL">
      <bpmn:process id="p1">
        <bpmn:startEvent id="start"/>
        <bpmn:task id="task"/>
        <bpmn:endEvent id="end"/>
        <bpmn:sequenceFlow id="flow1" sourceRef="start" targetRef="task"/>
        <bpmn:sequenceFlow id="flow2" sourceRef="task" targetRef="end"/>
        <bpmn:sequenceFlow id="flow3" sourceRef="task" targetRef="start"/>
      </bpmn:process>
    </bpmn:definitions>'''
    _,findings,passed=main.validate_bpmn_document(xml,['task'],2)
    assert passed is False
    assert any('Start Event' in x for x in findings)
