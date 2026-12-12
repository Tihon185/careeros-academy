import pytest
from fastapi import HTTPException
import app.main as main


@pytest.mark.asyncio
async def test_student_cannot_access_course_from_another_tenant(monkeypatch):
    async def membership(_user, roles=None):
        return {'organization_id':'org-a','role':'student'}
    async def select(table, params):
        if table == 'course_versions':
            return [{'id':'version-x','course_id':'course-x','status':'published','package_version':'1.0.0','manifest_public':{}}]
        if table == 'courses':
            return [{'id':'course-x','organization_id':'org-b','slug':'foreign','title':'Foreign','summary':'','level':'intermediate','active_version_id':'version-x'}]
        raise AssertionError(table)
    monkeypatch.setattr(main, 'require_membership', membership)
    monkeypatch.setattr(main, 'db_select', select)
    with pytest.raises(HTTPException) as exc:
        await main.require_version_access({'id':'student-1'}, 'version-x')
    assert exc.value.status_code == 404


@pytest.mark.asyncio
async def test_student_requires_active_enrollment(monkeypatch):
    async def membership(_user, roles=None):
        return {'organization_id':'org-a','role':'student'}
    async def select(table, params):
        if table == 'course_versions':
            return [{'id':'version-a','course_id':'course-a','status':'published','package_version':'1.0.0','manifest_public':{}}]
        if table == 'courses':
            return [{'id':'course-a','organization_id':'org-a','slug':'course','title':'Course','summary':'','level':'intermediate','active_version_id':'version-a'}]
        if table == 'enrollments':
            return []
        raise AssertionError(table)
    monkeypatch.setattr(main, 'require_membership', membership)
    monkeypatch.setattr(main, 'db_select', select)
    with pytest.raises(HTTPException) as exc:
        await main.require_version_access({'id':'student-1'}, 'version-a')
    assert exc.value.status_code == 403


@pytest.mark.asyncio
async def test_active_student_enrollment_grants_access(monkeypatch):
    async def membership(_user, roles=None):
        return {'organization_id':'org-a','role':'student'}
    async def select(table, params):
        if table == 'course_versions':
            return [{'id':'version-a','course_id':'course-a','status':'published','package_version':'1.0.0','manifest_public':{}}]
        if table == 'courses':
            return [{'id':'course-a','organization_id':'org-a','slug':'course','title':'Course','summary':'','level':'intermediate','active_version_id':'version-a'}]
        if table == 'enrollments':
            return [{'id':'enrol-a','status':'active'}]
        raise AssertionError(table)
    monkeypatch.setattr(main, 'require_membership', membership)
    monkeypatch.setattr(main, 'db_select', select)
    result = await main.require_version_access({'id':'student-1'}, 'version-a')
    assert result[1]['slug'] == 'course'
    assert result[2]['id'] == 'version-a'


@pytest.mark.asyncio
async def test_sql_dataset_route_checks_lesson_unlock_before_returning_dataset(monkeypatch):
    async def version_access(_user,_version):
        return {'organization_id':'org-1','role':'student'}, {}, {}
    async def find_lesson(*_args):
        raise HTTPException(403, {'message':'lesson locked'})
    monkeypatch.setattr(main,'require_version_access',version_access)
    monkeypatch.setattr(main,'find_lesson',find_lesson)
    with pytest.raises(HTTPException) as exc:
        await main.sql_dataset('version-1','locked-lesson','sql-block',{'id':'student-1'})
    assert exc.value.status_code==403


@pytest.mark.asyncio
async def test_public_config_does_not_expose_server_secret(monkeypatch):
    from types import SimpleNamespace
    monkeypatch.setattr(main,'settings',SimpleNamespace(
        supabase_url='https://example.supabase.co',
        publishable_key='sb_publishable_public',
        service_key='sb_secret_private',
        configured=True
    ))
    result=await main.public_config()
    assert result=={
        'supabase_url':'https://example.supabase.co',
        'supabase_publishable_key':'sb_publishable_public',
        'configured':True
    }
    assert 'sb_secret_private' not in repr(result)
