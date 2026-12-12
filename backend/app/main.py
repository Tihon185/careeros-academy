from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
import time
import uuid
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Literal
from urllib.parse import quote

from fastapi import Depends, FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, EmailStr, Field

from .config import settings
from .course_packages import validate_course_package
from .supabase import gateway

PLATFORM_DIR = Path(__file__).resolve().parents[2]
PACKAGE_DIR = PLATFORM_DIR / 'packages'
STATIC_DIR = Path(__file__).resolve().parents[1] / 'static'

app = FastAPI(title='CareerOS Academy API', version='1.0.0', docs_url='/api/docs' if settings.environment != 'production' else None, redoc_url=None)
if STATIC_DIR.exists():
    app.mount('/assets', StaticFiles(directory=STATIC_DIR / 'assets'), name='assets')

AUTH_CACHE: dict[str, tuple[dict[str,Any], float]] = {}
AUTH_CACHE_TTL = 20.0


def utcnow() -> datetime:
    return datetime.now(timezone.utc)

def iso(dt: datetime | None = None) -> str:
    return (dt or utcnow()).isoformat()

def safe_email(value: str) -> str:
    return value.strip().lower()

async def current_user(request: Request) -> dict[str,Any]:
    auth = request.headers.get('authorization','')
    if not auth.lower().startswith('bearer '):
        raise HTTPException(401,'Войди в CareerOS Academy.')
    token = auth.split(' ',1)[1].strip()
    if not token:
        raise HTTPException(401,'Отсутствует access token.')
    cache_key = hashlib.sha256(token.encode()).hexdigest()
    cached = AUTH_CACHE.get(cache_key)
    now = time.monotonic()
    if cached and cached[1] > now:
        return {**cached[0], '_access_token': token}
    user = await gateway.auth_user(token)
    AUTH_CACHE[cache_key] = ({k:v for k,v in user.items() if k != '_access_token'}, now + AUTH_CACHE_TTL)
    return {**user, '_access_token': token}

async def db_select(table: str, params: dict[str,Any]) -> list[dict[str,Any]]:
    return await gateway.select(table, params, admin=True)

async def db_insert(table: str, data: dict[str,Any] | list[dict[str,Any]]) -> list[dict[str,Any]]:
    return await gateway.insert(table, data, admin=True)

async def db_patch(table: str, params: dict[str,Any], data: dict[str,Any]) -> list[dict[str,Any]]:
    return await gateway.patch(table, params, data, admin=True)

async def db_delete(table: str, params: dict[str,Any]) -> None:
    await gateway.delete(table, params, admin=True)

async def get_active_memberships(user: dict[str,Any]) -> list[dict[str,Any]]:
    return await db_select('organization_memberships', {
        'select':'id,organization_id,user_id,role,status,joined_at',
        'user_id':f"eq.{user['id']}",'status':'eq.active','order':'created_at.asc'
    })

async def require_membership(user: dict[str,Any], roles: set[str] | None = None) -> dict[str,Any]:
    memberships = await get_active_memberships(user)
    if not memberships:
        raise HTTPException(403,'У этого аккаунта нет активного приглашения в академию.')
    if len(memberships) > 1:
        # MVP user experience supports one workspace; schema supports more tenants.
        memberships.sort(key=lambda m: 0 if m['role']=='owner' else 1)
    membership = memberships[0]
    if roles and membership['role'] not in roles:
        raise HTTPException(403,'У тебя нет прав для этого действия.')
    return membership

async def require_owner(user: dict[str,Any]) -> dict[str,Any]:
    membership = await require_membership(user)
    if membership['role'] not in {'owner','organization_admin'}:
        raise HTTPException(403,'Это действие доступно только владельцу академии.')
    return membership

async def require_version_access(user: dict[str,Any], version_id: str) -> tuple[dict[str,Any],dict[str,Any],dict[str,Any]]:
    """Enforce tenant boundary and, for students, a published active enrollment."""
    membership=await require_membership(user)
    versions=await db_select('course_versions', {'select':'id,course_id,status,package_version,manifest_public','id':f'eq.{version_id}','limit':'1'})
    if not versions:
        raise HTTPException(404,'Версия курса не найдена.')
    version=versions[0]
    courses=await db_select('courses', {'select':'id,organization_id,slug,title,summary,level,active_version_id','id':f"eq.{version['course_id']}",'limit':'1'})
    if not courses or courses[0]['organization_id']!=membership['organization_id']:
        # Do not disclose whether a foreign tenant's course/version exists.
        raise HTTPException(404,'Курс не найден.')
    course=courses[0]
    if membership['role'] not in {'owner','organization_admin'}:
        if version['status']!='published' or course.get('active_version_id')!=version_id:
            raise HTTPException(404,'Опубликованная версия курса недоступна.')
        enrollment=await db_select('enrollments', {'select':'id,status','organization_id':f"eq.{membership['organization_id']}",'course_version_id':f'eq.{version_id}','user_id':f"eq.{user['id']}",'status':'eq.active','limit':'1'})
        if not enrollment:
            raise HTTPException(403,'Ты не зачислен на эту версию курса.')
    return membership,course,version

async def create_owner_workspace(user: dict[str,Any]) -> dict[str,Any] | None:
    email = safe_email(user.get('email',''))
    if not settings.owner_email or email != settings.owner_email:
        return None
    orgs = await db_select('organizations', {'select':'id,slug,name,owner_user_id','owner_user_id':f"eq.{user['id']}",'limit':'1'})
    if orgs:
        org = orgs[0]
    else:
        slug = 'careeros-academy'
        created = await db_insert('organizations', {'slug':slug,'name':settings.organization_name,'owner_user_id':user['id']})
        org = created[0]
    memberships = await db_select('organization_memberships', {'select':'id,status,role','organization_id':f"eq.{org['id']}",'user_id':f"eq.{user['id']}",'limit':'1'})
    if not memberships:
        await db_insert('organization_memberships', {'organization_id':org['id'],'user_id':user['id'],'role':'owner','status':'active','joined_at':iso()})
    elif memberships[0]['status']!='active' or memberships[0]['role']!='owner':
        await db_patch('organization_memberships', {'id':f"eq.{memberships[0]['id']}"}, {'role':'owner','status':'active','joined_at':iso()})
    return org

async def accept_pending_invitations(user: dict[str,Any]) -> None:
    if not user.get('email_confirmed_at'):
        return
    pending = await db_select('invitations', {'select':'id,organization_id,user_id,email,expires_at,status','user_id':f"eq.{user['id']}",'status':'eq.pending'})
    for inv in pending:
        if safe_email(inv['email']) != safe_email(user.get('email','')):
            continue
        try:
            exp = datetime.fromisoformat(inv['expires_at'].replace('Z','+00:00'))
        except Exception:
            exp = utcnow() - timedelta(seconds=1)
        if exp <= utcnow():
            await db_patch('invitations', {'id':f"eq.{inv['id']}"}, {'status':'expired'})
            await db_patch('organization_memberships', {'organization_id':f"eq.{inv['organization_id']}",'user_id':f"eq.{user['id']}"}, {'status':'removed'})
            continue
        memberships = await db_select('organization_memberships', {'select':'id,status','organization_id':f"eq.{inv['organization_id']}",'user_id':f"eq.{user['id']}"})
        if memberships:
            await db_patch('organization_memberships', {'id':f"eq.{memberships[0]['id']}"}, {'status':'active','joined_at':iso()})
        # Enroll before marking the invitation accepted. If the enrollment step
        # fails, the still-pending invitation is retried on the next bootstrap.
        await ensure_active_enrollments(inv['organization_id'], user['id'])
        await db_patch('invitations', {'id':f"eq.{inv['id']}"}, {'status':'accepted','accepted_at':iso()})

async def ensure_active_enrollments(org_id: str, user_id: str) -> None:
    """Enroll a newly accepted member into all currently published course versions."""
    courses=await db_select('courses', {'select':'id,active_version_id','organization_id':f'eq.{org_id}'})
    for course in courses:
        version_id=course.get('active_version_id')
        if not version_id:
            continue
        versions=await db_select('course_versions', {'select':'id,status','id':f'eq.{version_id}','limit':'1'})
        if not versions or versions[0]['status']!='published':
            continue
        existing=await db_select('enrollments', {'select':'id,status','course_version_id':f'eq.{version_id}','user_id':f'eq.{user_id}','limit':'1'})
        if existing:
            if existing[0]['status']=='revoked':
                await db_patch('enrollments', {'id':f"eq.{existing[0]['id']}"}, {'status':'active','completed_at':None})
        else:
            await db_insert('enrollments', {'organization_id':org_id,'course_id':course['id'],'course_version_id':version_id,'user_id':user_id,'status':'active'})

async def award_xp(user_id: str, org_id: str, event_key: str, event_type: str, points: int, metadata: dict[str,Any] | None = None) -> None:
    # One atomic insert; the DB unique key makes duplicate submissions idempotent.
    await gateway.request(
        'POST', 'xp_ledger', params={'on_conflict':'user_id,event_key'},
        data={'user_id':user_id,'organization_id':org_id,'event_key':event_key,
              'event_type':event_type,'xp':points,'metadata':metadata or {}},
        admin=True, prefer='resolution=ignore-duplicates,return=minimal'
    )

async def audit(org_id: str, actor: str, event_type: str, target_type: str | None = None, target_id: str | None = None, metadata: dict[str,Any] | None = None) -> None:
    await db_insert('audit_events', {'organization_id':org_id,'actor_user_id':actor,'event_type':event_type,'target_type':target_type,'target_id':target_id,'metadata':metadata or {}})

async def import_validated_package(org_id: str, actor_id: str, raw: bytes, *, publish: bool = True) -> dict[str,Any]:
    parsed = validate_course_package(raw, settings.max_package_bytes)
    manifest = parsed['manifest']; course_data = manifest['course']
    course_rows = await db_select('courses', {'select':'id,active_version_id','organization_id':f"eq.{org_id}",'slug':f"eq.{course_data['slug']}"})
    if course_rows:
        course_id = course_rows[0]['id']
    else:
        course = (await db_insert('courses', {'organization_id':org_id,'slug':course_data['slug'],'title':course_data['title'],'summary':course_data['summary'],'level':course_data['level']}))[0]
        course_id = course['id']
    duplicate = await db_select('course_versions', {'select':'id,status,package_checksum','course_id':f'eq.{course_id}','package_version':f"eq.{manifest['package_version']}"})
    if duplicate and duplicate[0]['status']=='published':
        if duplicate[0].get('package_checksum') != parsed['checksum']:
            raise HTTPException(409,'Эта версия курса уже опубликована с другим содержимым. Увеличь package_version и импортируй новую версию.')
        version_id=duplicate[0]['id']
        if publish:
            # Reconcile a previously published package if a deploy was interrupted
            # after publishing but before its active pointer/enrollments were written.
            await db_patch('courses', {'id':f'eq.{course_id}'}, {'active_version_id':version_id})
            members=await db_select('organization_memberships', {'select':'user_id','organization_id':f'eq.{org_id}','status':'eq.active'})
            existing=await db_select('enrollments', {'select':'user_id','course_version_id':f'eq.{version_id}'})
            existing_users={row['user_id'] for row in existing}
            missing=[{'organization_id':org_id,'course_id':course_id,'course_version_id':version_id,'user_id':m['user_id'],'status':'active'} for m in members if m['user_id'] not in existing_users]
            if missing: await db_insert('enrollments', missing)
        return {'course_id':course_id,'course_version_id':version_id,'status':'published','already_imported':True}
    if duplicate:
        # A draft can be a partially imported version after an interrupted request.
        # Rebuild its children from the validated package to make retries safe.
        version_id=duplicate[0]['id']
        await db_delete('course_modules', {'course_version_id':f'eq.{version_id}'})
        await db_delete('course_lessons', {'course_version_id':f'eq.{version_id}'})
        await db_delete('course_assessments', {'course_version_id':f'eq.{version_id}'})
        await db_delete('course_assets', {'course_version_id':f'eq.{version_id}'})
        await db_patch('course_versions', {'id':f'eq.{version_id}'}, {
            'manifest_public':parsed['public_manifest'],'package_checksum':parsed['checksum'],
            'learning_engine_min_version':manifest['compatibility']['min_learning_engine_version']
        })
    else:
        version = (await db_insert('course_versions', {
        'course_id':course_id,'package_id':manifest['package_id'],'package_version':manifest['package_version'],
        'schema_version':manifest['schema_version'],'learning_engine_min_version':manifest['compatibility']['min_learning_engine_version'],
        'manifest_public':parsed['public_manifest'],'package_checksum':parsed['checksum'],'status':'draft','created_by':actor_id
        }))[0]
        version_id=version['id']
    # Bulk inserts reduce first-time bootstrap latency and keep package import bounded.
    module_rows = await db_insert('course_modules', [
        {'course_version_id':version_id,'module_key':module['id'],'title':module['title'],
         'description':module.get('description',''),'sort_order':module['order']}
        for module in manifest['modules']
    ])
    module_ids = {row['module_key']: row['id'] for row in module_rows}
    lesson_lookup = {item['lesson']['lesson_id']: item['lesson'] for item in parsed['lessons']}
    lesson_rows = []
    for module in manifest['modules']:
        for lesson_info in module['lessons']:
            lesson = lesson_lookup[lesson_info['id']]
            lesson_rows.append({
                'course_version_id':version_id,'module_id':module_ids[module['id']],
                'lesson_key':lesson['lesson_id'],'title':lesson['title'],
                'sort_order':lesson['sequence'],'estimated_minutes':lesson['estimated_minutes'],
                'learning_outcomes':lesson['learning_outcomes'],'lesson_content':lesson
            })
    if lesson_rows:
        await db_insert('course_lessons', lesson_rows)
    assessment_rows = []
    for item in parsed['private_payloads']:
        pdata=item['data']
        assessment_rows.append({
            'course_version_id':version_id,'assessment_ref':item['id'],
            'kind':pdata.get('kind',item['kind']),'protected_data':pdata
        })
    if assessment_rows:
        await db_insert('course_assessments', assessment_rows)
    asset_rows = []
    for asset in parsed['assets']:
        try: text_content=asset['content'].decode('utf-8')
        except UnicodeDecodeError: text_content=None
        asset_rows.append({
            'course_version_id':version_id,'asset_key':asset['id'],'media_type':asset['media_type'],
            'content_text':text_content,'content_bytes':None if text_content is not None else '\\x'+asset['content'].hex(),
            'sha256':asset['sha256']
        })
    if asset_rows:
        await db_insert('course_assets', asset_rows)
    if publish:
        await db_patch('course_versions', {'id':f'eq.{version_id}'}, {'status':'published','published_at':iso()})
        await db_patch('courses', {'id':f'eq.{course_id}'}, {'active_version_id':version_id,'title':course_data['title'],'summary':course_data['summary'],'level':course_data['level']})
        members=await db_select('organization_memberships', {'select':'user_id','organization_id':f'eq.{org_id}','status':'eq.active'})
        existing=await db_select('enrollments', {'select':'user_id','course_version_id':f'eq.{version_id}'})
        existing_users={row['user_id'] for row in existing}
        missing=[{'organization_id':org_id,'course_id':course_id,'course_version_id':version_id,'user_id':m['user_id'],'status':'active'} for m in members if m['user_id'] not in existing_users]
        if missing: await db_insert('enrollments', missing)
    await audit(org_id,actor_id,'course.package.imported','course_version',version_id,{'package_id':manifest['package_id'],'package_version':manifest['package_version'],'published':publish})
    return {'course_id':course_id,'course_version_id':version_id,'status':'published' if publish else 'draft','already_imported':False}

async def seed_default_packages(org_id: str, actor_id: str) -> int:
    # Idempotently seed each package. A partially completed first run must not
    # prevent missing courses from being added on the next bootstrap.
    count=0
    for archive in sorted(PACKAGE_DIR.glob('*.zip')):
        try:
            result=await import_validated_package(org_id,actor_id,archive.read_bytes(),publish=True)
            if not result.get('already_imported'): count+=1
        except Exception as exc:
            # Keep bootstrap usable; report error in logs without secrets.
            print(f'Course seed failed for {archive.name}: {type(exc).__name__}: {exc}')
    return count

async def course_context(user: dict[str,Any], slug: str) -> tuple[dict[str,Any],dict[str,Any],dict[str,Any]]:
    membership=await require_membership(user)
    courses=await db_select('courses', {'select':'id,organization_id,slug,title,summary,level,active_version_id','organization_id':f"eq.{membership['organization_id']}",'slug':f'eq.{slug}','limit':'1'})
    if not courses: raise HTTPException(404,'Курс не найден.')
    course=courses[0]
    if not course.get('active_version_id'): raise HTTPException(404,'У курса пока нет опубликованной версии.')
    versions=await db_select('course_versions', {'select':'id,status,package_version,manifest_public,created_at,published_at','id':f"eq.{course['active_version_id']}",'limit':'1'})
    if not versions or versions[0]['status']!='published': raise HTTPException(404,'Опубликованная версия курса недоступна.')
    version=versions[0]
    enrollment=await db_select('enrollments', {'select':'id,status','course_version_id':f"eq.{version['id']}",'user_id':f"eq.{user['id']}",'status':'eq.active','limit':'1'})
    if not enrollment and membership['role'] not in {'owner','organization_admin'}:
        raise HTTPException(403,'Ты не зачислен на этот курс.')
    return membership,course,version

async def find_lesson(version_id: str, lesson_key: str, user_id: str | None = None) -> dict[str,Any]:
    rows=await db_select('course_lessons', {'select':'id,course_version_id,module_id,lesson_key,title,sort_order,estimated_minutes,learning_outcomes,lesson_content','course_version_id':f'eq.{version_id}','lesson_key':f'eq.{lesson_key}','limit':'1'})
    if not rows: raise HTTPException(404,'Урок не найден.')
    lesson=rows[0]
    if user_id:
        # Sequential progression follows module.order then lesson.sort_order.
        modules=await db_select('course_modules', {'select':'id,sort_order','course_version_id':f'eq.{version_id}','id':f"eq.{lesson['module_id']}",'limit':'1'})
        if not modules: raise HTTPException(404,'Модуль урока не найден.')
        module_order=modules[0]['sort_order']
        previous=await db_select('course_lessons', {
            'select':'lesson_key','module_id':f"eq.{lesson['module_id']}",
            'sort_order':f"lt.{lesson['sort_order']}",'order':'sort_order.desc','limit':'1'
        })
        if not previous:
            previous_modules=await db_select('course_modules', {
                'select':'id','course_version_id':f'eq.{version_id}',
                'sort_order':f'lt.{module_order}','order':'sort_order.desc','limit':'1'
            })
            if previous_modules:
                previous=await db_select('course_lessons', {
                    'select':'lesson_key','module_id':f"eq.{previous_modules[0]['id']}",
                    'order':'sort_order.desc','limit':'1'
                })
        if previous:
            completed=await db_select('lesson_progress', {
                'select':'id','user_id':f'eq.{user_id}','course_version_id':f'eq.{version_id}',
                'lesson_key':f"eq.{previous[0]['lesson_key']}",'status':'eq.completed','limit':'1'
            })
            if not completed:
                raise HTTPException(403,{'message':'Этот урок пока закрыт. Сначала заверши предыдущий урок.','required_lesson_key':previous[0]['lesson_key']})
    return lesson

def find_block(lesson: dict[str,Any], block_id: str) -> dict[str,Any]:
    block=next((x for x in lesson['lesson_content'].get('blocks',[]) if x['id']==block_id),None)
    if not block: raise HTTPException(404,'Учебный блок не найден.')
    return block

class InviteBody(BaseModel):
    email: EmailStr
    display_name: str = Field(default='',max_length=100)

class CheckpointBody(BaseModel):
    course_version_id: str
    lesson_key: str
    block_id: str
    selected_option_id: str | None = None
    selected_option_ids: list[str] = Field(default_factory=list, max_length=20)
    matching_pairs: dict[str,str] = Field(default_factory=dict, max_length=50)
    ordered_item_ids: list[str] = Field(default_factory=list, max_length=50)

class BlockProgressBody(BaseModel):
    course_version_id: str
    lesson_key: str
    block_id: str

class PracticeBody(BaseModel):
    course_version_id: str
    lesson_key: str
    block_id: str
    content: str = Field(min_length=1,max_length=30000)
    submit: bool = False
    self_review: dict[str,bool] = Field(default_factory=dict)

class NoteBody(BaseModel):
    course_version_id: str
    lesson_key: str
    content: str = Field(default='',max_length=12000)

class SQLRunBody(BaseModel):
    course_version_id: str
    lesson_key: str
    block_id: str
    query: str = Field(min_length=1,max_length=10000)

class LabDraftBody(BaseModel):
    course_version_id: str
    lesson_key: str
    block_id: str
    lab_type: Literal['sql','bpmn']
    content: str = Field(min_length=1,max_length=1_000_000)

class BPMNSubmitBody(BaseModel):
    course_version_id: str
    lesson_key: str
    block_id: str
    xml: str = Field(min_length=30,max_length=1_000_000)

class ExamSubmitBody(BaseModel):
    answers: dict[str,str]

@app.middleware('http')
async def secure_headers(request: Request, call_next):
    response=await call_next(request)
    response.headers['X-Content-Type-Options']='nosniff'
    response.headers['X-Frame-Options']='DENY'
    response.headers['Referrer-Policy']='strict-origin-when-cross-origin'
    response.headers['Permissions-Policy']='camera=(), microphone=(), geolocation=()'
    response.headers['Content-Security-Policy']=(
        "default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data: blob:; font-src 'self' data:; connect-src 'self' https://*.supabase.co wss://*.supabase.co; "
        "worker-src 'self' blob:; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'"
    )
    if request.url.scheme=='https' or os.getenv('RENDER')=='true':
        response.headers['Strict-Transport-Security']='max-age=31536000; includeSubDomains'
    if request.url.path.startswith('/api/'):
        response.headers['Cache-Control']='no-store'
    return response

@app.get('/api/health')
async def health():
    return {'status':'ok' if settings.configured else 'configuration_required','supabase_configured':settings.configured,'platform_version':'1.0.0'}

@app.get('/api/config')
async def public_config():
    if not settings.supabase_url or not settings.publishable_key:
        return {'supabase_url':None,'supabase_publishable_key':None,'configured':False}
    return {'supabase_url':settings.supabase_url,'supabase_publishable_key':settings.publishable_key,'configured':settings.configured}

@app.post('/api/bootstrap')
async def bootstrap(user: dict[str,Any]=Depends(current_user)):
    org=await create_owner_workspace(user)
    await accept_pending_invitations(user)
    memberships=await get_active_memberships(user)
    if not memberships:
        raise HTTPException(403,'Аккаунт ещё не приглашён в CareerOS Academy. Попроси владельца отправить приглашение.')
    if org:
        membership=next((m for m in memberships if m['organization_id']==org['id']),memberships[0])
    else:
        membership=memberships[0]
    if membership['role']=='owner':
        seeded=await seed_default_packages(membership['organization_id'],user['id'])
    else: seeded=0
    organizations=[]
    for m in memberships:
        rows=await db_select('organizations', {'select':'id,slug,name','id':f"eq.{m['organization_id']}",'limit':'1'})
        if rows: organizations.append({**rows[0],'role':m['role']})
    return {'user':{'id':user['id'],'email':user.get('email'),'display_name':user.get('user_metadata',{}).get('name') or ''},'membership':membership,'organizations':organizations,'seeded_courses':seeded}

@app.get('/api/me')
async def me(user: dict[str,Any]=Depends(current_user)):
    membership=await require_membership(user)
    org=await db_select('organizations', {'select':'id,slug,name','id':f"eq.{membership['organization_id']}",'limit':'1'})
    profiles=await db_select('profiles', {'select':'display_name,email','id':f"eq.{user['id']}",'limit':'1'})
    return {'user':{'id':user['id'],'email':user.get('email')},'profile':profiles[0] if profiles else {},'membership':membership,'organization':org[0] if org else None}

@app.get('/api/courses')
async def list_courses(user: dict[str,Any]=Depends(current_user)):
    membership=await require_membership(user)
    courses=await db_select('courses', {'select':'id,organization_id,slug,title,summary,level,active_version_id','organization_id':f"eq.{membership['organization_id']}",'order':'title.asc'})
    result=[]
    for course in courses:
        if not course.get('active_version_id'): continue
        versions=await db_select('course_versions', {'select':'id,status,package_version,manifest_public','id':f"eq.{course['active_version_id']}",'limit':'1'})
        if not versions or versions[0]['status']!='published': continue
        v=versions[0]
        if membership['role'] not in {'owner','organization_admin'}:
            enrolled=await db_select('enrollments', {'select':'id','course_version_id':f"eq.{v['id']}",'user_id':f"eq.{user['id']}",'status':'eq.active','limit':'1'})
            if not enrolled:
                continue
        lessons=await db_select('course_lessons', {'select':'lesson_key','course_version_id':f"eq.{v['id']}"})
        progress=await db_select('lesson_progress', {'select':'lesson_key,status','course_version_id':f"eq.{v['id']}",'user_id':f"eq.{user['id']}"})
        done=sum(1 for p in progress if p['status']=='completed')
        result.append({'id':course['id'],'slug':course['slug'],'title':course['title'],'summary':course['summary'],'level':course['level'],'course_version_id':v['id'],'package_version':v['package_version'],'lesson_count':len(lessons),'completed_lessons':done,'progress_percent':round(done/max(len(lessons),1)*100),'estimated_minutes':v['manifest_public']['course'].get('estimated_minutes',0)})
    return result

@app.get('/api/courses/{slug}')
async def course_detail(slug: str,user: dict[str,Any]=Depends(current_user)):
    membership,course,version=await course_context(user,slug)
    modules=await db_select('course_modules', {'select':'id,module_key,title,description,sort_order','course_version_id':f"eq.{version['id']}",'order':'sort_order.asc'})
    lessons=await db_select('course_lessons', {'select':'lesson_key,title,sort_order,estimated_minutes,learning_outcomes,module_id','course_version_id':f"eq.{version['id']}",'order':'sort_order.asc'})
    progress=await db_select('lesson_progress', {'select':'lesson_key,status,completed_at','course_version_id':f"eq.{version['id']}",'user_id':f"eq.{user['id']}"})
    prog={x['lesson_key']:x for x in progress}
    can_unlock_next=True
    for m in modules:
        module_lessons=[]
        for lesson in [l for l in lessons if l['module_id']==m['id']]:
            status=prog.get(lesson['lesson_key'],{}).get('status','not_started')
            module_lessons.append({**lesson,'status':status,'is_unlocked':can_unlock_next or status=='completed'})
            if status!='completed': can_unlock_next=False
        m['lessons']=module_lessons
    return {'course':course,'version':{'id':version['id'],'package_version':version['package_version']},'manifest':version['manifest_public'],'modules':modules,'lesson_count':len(lessons),'completed_lessons':sum(1 for p in progress if p['status']=='completed')}

@app.get('/api/courses/{slug}/lessons/{lesson_key}')
async def get_lesson(slug: str,lesson_key: str,user: dict[str,Any]=Depends(current_user)):
    membership,course,version=await course_context(user,slug)
    lesson=await find_lesson(version['id'],lesson_key,user['id'])
    blocks=lesson['lesson_content']['blocks']
    # Never include protected grader definitions or answer keys in learner payloads.
    notes=await db_select('lesson_notes', {'select':'content,updated_at','user_id':f"eq.{user['id']}",'course_version_id':f"eq.{version['id']}",'lesson_key':f'eq.{lesson_key}','limit':'1'})
    progress=await db_select('block_progress', {'select':'block_id,status','user_id':f"eq.{user['id']}",'course_version_id':f"eq.{version['id']}",'lesson_key':f'eq.{lesson_key}'})
    attempts=await db_select('checkpoint_attempts', {'select':'block_id,correct,created_at','user_id':f"eq.{user['id']}",'course_version_id':f"eq.{version['id']}",'lesson_key':f'eq.{lesson_key}'})
    practices=await db_select('practice_submissions', {'select':'id,block_id,submission_text,status,self_review,updated_at','user_id':f"eq.{user['id']}",'course_version_id':f"eq.{version['id']}",'lesson_key':f'eq.{lesson_key}','order':'created_at.desc'})
    lab_attempts=await db_select('lab_attempts', {'select':'block_id,lab_type,passed,created_at','user_id':f"eq.{user['id']}",'course_version_id':f"eq.{version['id']}",'lesson_key':f'eq.{lesson_key}','order':'created_at.desc'})
    latest_practices={}
    for item in practices: latest_practices.setdefault(item['block_id'],item)
    return {'lesson':{k:lesson[k] for k in ('lesson_key','title','estimated_minutes','learning_outcomes','lesson_content')},'blocks':blocks,'progress':progress,'checkpoint_attempts':attempts,'practices':latest_practices,'lab_attempts':lab_attempts,'note':notes[0] if notes else {'content':''}}

@app.post('/api/progress/block')
async def mark_block(body: BlockProgressBody,user: dict[str,Any]=Depends(current_user)):
    membership,_,_=await require_version_access(user,body.course_version_id)
    lesson=await find_lesson(body.course_version_id,body.lesson_key,user['id'])
    block=find_block(lesson,body.block_id)
    if block['type'] in {'single_choice','multi_select','true_false','matching','ordering','practice_submission','sql_lab','bpmn_lab','api_mock_lab'}:
        raise HTTPException(400,'Этот тип блока завершается через собственный интерактивный сценарий.')
    existing=await db_select('block_progress', {'select':'id','user_id':f"eq.{user['id']}",'course_version_id':f'eq.{body.course_version_id}','lesson_key':f'eq.{body.lesson_key}','block_id':f'eq.{body.block_id}','limit':'1'})
    if existing:
        await db_patch('block_progress', {'id':f"eq.{existing[0]['id']}"}, {'status':'completed','completed_at':iso()})
    else:
        await db_insert('block_progress', {'user_id':user['id'],'course_version_id':body.course_version_id,'lesson_key':body.lesson_key,'block_id':body.block_id,'status':'completed','completed_at':iso()})
    await award_xp(user['id'],membership['organization_id'],f"block:{body.course_version_id}:{body.lesson_key}:{body.block_id}",'learning_block',2,{'block_type':block['type']})
    return {'block_id':body.block_id,'completed':True}

@app.post('/api/checkpoints/attempt')
async def submit_checkpoint(body: CheckpointBody,user: dict[str,Any]=Depends(current_user)):
    membership,_,_=await require_version_access(user,body.course_version_id)
    lesson=await find_lesson(body.course_version_id,body.lesson_key,user['id'])
    block=find_block(lesson,body.block_id)
    supported={'single_choice','true_false','multi_select','matching','ordering'}
    if block['type'] not in supported:
        raise HTTPException(400,'Этот блок не является checkpoint.')
    ref=block.get('assessment_ref')
    if not ref: raise HTTPException(500,'У checkpoint отсутствует assessment_ref.')
    rows=await db_select('course_assessments', {'select':'protected_data,kind','course_version_id':f'eq.{body.course_version_id}','assessment_ref':f'eq.{ref}','limit':'1'})
    if not rows: raise HTTPException(404,'Защищённый ключ проверки не найден.')
    key=rows[0]['protected_data']
    if block['type']=='multi_select':
        selected_ids=sorted(set(body.selected_option_ids))
        expected_ids=sorted(set(str(x) for x in key.get('correct_option_ids',[])))
        allowed_ids={str(x.get('id')) for x in block['payload'].get('options',[]) if x.get('id')}
        if not selected_ids:
            raise HTTPException(400,'Выбери хотя бы один вариант ответа.')
        if not set(selected_ids).issubset(allowed_ids):
            raise HTTPException(400,'Ответ содержит неизвестный вариант.')
        correct=bool(expected_ids) and selected_ids==expected_ids
        selected_value=json.dumps(selected_ids,ensure_ascii=False)
        correct_payload={'correct_option_ids':expected_ids}
    elif block['type']=='matching':
        left_ids={str(x.get('id')) for x in block['payload'].get('pairs',[]) if x.get('id')}
        right_ids={str(x.get('id')) for x in block['payload'].get('right_options',[]) if x.get('id')}
        selected={str(k):str(v) for k,v in body.matching_pairs.items()}
        if not left_ids or set(selected)!=left_ids or any(v not in right_ids for v in selected.values()):
            raise HTTPException(400,'Сопоставь каждый элемент с одним из доступных вариантов.')
        expected={str(k):str(v) for k,v in key.get('correct_pairs',{}).items()}
        if set(expected)!=left_ids or any(v not in right_ids for v in expected.values()):
            raise HTTPException(500,'Ключ сопоставления курса настроен некорректно.')
        correct=selected==expected
        selected_value=json.dumps(selected,ensure_ascii=False,sort_keys=True)
        correct_payload={'correct_pairs':expected}
    elif block['type']=='ordering':
        item_ids=[str(x.get('id')) for x in block['payload'].get('items',[]) if x.get('id')]
        selected=[str(x) for x in body.ordered_item_ids]
        expected=[str(x) for x in key.get('correct_order_ids',[])]
        if not item_ids or len(set(item_ids))!=len(item_ids) or len(selected)!=len(item_ids) or set(selected)!=set(item_ids):
            raise HTTPException(400,'Расположи каждый элемент ровно один раз.')
        if len(expected)!=len(item_ids) or set(expected)!=set(item_ids):
            raise HTTPException(500,'Ключ последовательности курса настроен некорректно.')
        correct=selected==expected
        selected_value=json.dumps(selected,ensure_ascii=False)
        correct_payload={'correct_order_ids':expected}
    else:
        if body.selected_option_id is None:
            raise HTTPException(400,'Выбери вариант ответа.')
        allowed_ids={str(x.get('id')) for x in block['payload'].get('options',[]) if x.get('id')}
        if str(body.selected_option_id) not in allowed_ids:
            raise HTTPException(400,'Ответ содержит неизвестный вариант.')
        correct_id=str(key.get('correct_option_id',''))
        correct=str(body.selected_option_id)==correct_id
        selected_value=str(body.selected_option_id)
        correct_payload={'correct_option_id':correct_id}
    explanation=key.get('explanation','')
    await db_insert('checkpoint_attempts', {'user_id':user['id'],'course_version_id':body.course_version_id,'lesson_key':body.lesson_key,'block_id':body.block_id,'assessment_ref':ref,'selected_option_id':selected_value,'correct':correct,'explanation':explanation})
    if correct:
        exists=await db_select('block_progress', {'select':'id','user_id':f"eq.{user['id']}",'course_version_id':f'eq.{body.course_version_id}','lesson_key':f'eq.{body.lesson_key}','block_id':f'eq.{body.block_id}','limit':'1'})
        if not exists:
            await db_insert('block_progress', {'user_id':user['id'],'course_version_id':body.course_version_id,'lesson_key':body.lesson_key,'block_id':body.block_id,'status':'completed','completed_at':iso()})
        await award_xp(user['id'],membership['organization_id'],f"checkpoint:{body.course_version_id}:{body.lesson_key}:{body.block_id}",'checkpoint_passed',5,{'assessment_ref':ref})
    return {'correct':correct,**correct_payload,'explanation':explanation,'attempt_recorded':True,'xp_awarded':5 if correct else 0}

@app.post('/api/practice/submissions')
async def save_practice(body: PracticeBody,user: dict[str,Any]=Depends(current_user)):
    membership,_,_=await require_version_access(user,body.course_version_id)
    lesson=await find_lesson(body.course_version_id,body.lesson_key,user['id'])
    block=find_block(lesson,body.block_id)
    if block['type']!='practice_submission': raise HTTPException(400,'Неверный тип блока для практической работы.')
    text=body.content.strip()
    minimum=max(30,int(block['payload'].get('minimum_characters',30)))
    if body.submit and len(text)<minimum:
        raise HTTPException(400,f'Для отправки нужно не менее {minimum} символов.')
    rubric=block['payload'].get('rubric',[])
    if body.submit:
        incomplete=[i for i in range(len(rubric)) if body.self_review.get(str(i)) is not True]
        if incomplete:
            raise HTTPException(400,{'message':'Перед отправкой отметь все критерии самопроверки.','missing_criteria':incomplete})
    rows=await db_select('practice_submissions', {'select':'id,status,submission_text,self_review','user_id':f"eq.{user['id']}",'course_version_id':f'eq.{body.course_version_id}','lesson_key':f'eq.{body.lesson_key}','block_id':f'eq.{body.block_id}','order':'created_at.desc','limit':'1'})
    if rows and rows[0]['status'] in {'submitted','reviewed'}:
        same_submission=(rows[0].get('submission_text','')==text and rows[0].get('self_review',{})==body.self_review)
        if body.submit and same_submission:
            return {'submission_id':rows[0]['id'],'status':rows[0]['status'],'updated_at':iso(),'already_submitted':True}
        raise HTTPException(409,'Работа уже отправлена и защищена от изменения. Для доработки нужен запрос на изменение от наставника.')
    status='submitted' if body.submit else 'draft'
    payload={'submission_text':text,'status':status,'self_review':body.self_review,'submitted_at':iso() if body.submit else None}
    if rows:
        result=await db_patch('practice_submissions', {'id':f"eq.{rows[0]['id']}"}, payload)
        submission_id=rows[0]['id']
    else:
        result=await db_insert('practice_submissions', {'user_id':user['id'],'course_version_id':body.course_version_id,'lesson_key':body.lesson_key,'block_id':body.block_id,**payload})
        submission_id=result[0]['id']
    if body.submit:
        existing=await db_select('block_progress', {'select':'id','user_id':f"eq.{user['id']}",'course_version_id':f'eq.{body.course_version_id}','lesson_key':f'eq.{body.lesson_key}','block_id':f'eq.{body.block_id}','limit':'1'})
        if not existing:
            await db_insert('block_progress', {'user_id':user['id'],'course_version_id':body.course_version_id,'lesson_key':body.lesson_key,'block_id':body.block_id,'status':'completed','completed_at':iso()})
        await award_xp(user['id'],membership['organization_id'],f"practice:{submission_id}",'practice_submitted',10,{'lesson_key':body.lesson_key})
    return {'submission_id':submission_id,'status':status,'updated_at':iso()}

@app.get('/api/practice/{course_version_id}/{lesson_key}/{block_id}/solution')
async def get_model_solution(course_version_id: str,lesson_key: str,block_id: str,user: dict[str,Any]=Depends(current_user)):
    await require_version_access(user,course_version_id)
    lesson=await find_lesson(course_version_id,lesson_key,user['id']); block=find_block(lesson,block_id)
    if block['type']!='practice_submission': raise HTTPException(400,'Это не блок практической работы.')
    submissions=await db_select('practice_submissions', {'select':'id,status','user_id':f"eq.{user['id']}",'course_version_id':f'eq.{course_version_id}','lesson_key':f'eq.{lesson_key}','block_id':f'eq.{block_id}','status':'in.(submitted,reviewed,changes_requested)','limit':'1'})
    if not submissions: raise HTTPException(403,'Сначала отправь собственную работу, затем откроется образец решения.')
    ref=f"{lesson_key}-model-solution"
    # Resolve by lesson reference in package; the ref naming convention is intentionally stable for the MVP seed packages.
    rows=await db_select('course_assessments', {'select':'protected_data','course_version_id':f'eq.{course_version_id}','assessment_ref':f'eq.{ref}','limit':'1'})
    if not rows:
        # Future authored packages can attach solution_ref on the practice block.
        ref=block.get('solution_ref')
        if ref: rows=await db_select('course_assessments', {'select':'protected_data','course_version_id':f'eq.{course_version_id}','assessment_ref':f'eq.{ref}','limit':'1'})
    if not rows: raise HTTPException(404,'Образец решения для этого упражнения пока не опубликован.')
    return rows[0]['protected_data']

@app.put('/api/notes')
async def save_note(body: NoteBody,user: dict[str,Any]=Depends(current_user)):
    await require_version_access(user,body.course_version_id)
    await find_lesson(body.course_version_id,body.lesson_key,user['id'])
    existing=await db_select('lesson_notes', {'select':'id','user_id':f"eq.{user['id']}",'course_version_id':f'eq.{body.course_version_id}','lesson_key':f'eq.{body.lesson_key}','limit':'1'})
    data={'content':body.content,'updated_at':iso()}
    if existing:
        await db_patch('lesson_notes', {'id':f"eq.{existing[0]['id']}"},data)
    else:
        await db_insert('lesson_notes', {'user_id':user['id'],'course_version_id':body.course_version_id,'lesson_key':body.lesson_key,**data})
    return {'saved':True,'updated_at':iso()}

@app.put('/api/labs/drafts')
async def save_lab_draft(body: LabDraftBody,user: dict[str,Any]=Depends(current_user)):
    await require_version_access(user,body.course_version_id)
    lesson=await find_lesson(body.course_version_id,body.lesson_key,user['id']); block=find_block(lesson,body.block_id)
    expected='sql_lab' if body.lab_type=='sql' else 'bpmn_lab'
    if block['type']!=expected: raise HTTPException(400,'Тип лаборатории не совпадает с учебным блоком.')
    rows=await db_select('practice_submissions', {'select':'id','user_id':f"eq.{user['id']}",'course_version_id':f'eq.{body.course_version_id}','lesson_key':f'eq.{body.lesson_key}','block_id':f'eq.{body.block_id}','status':'eq.draft','order':'created_at.desc','limit':'1'})
    payload={'submission_text':body.content,'status':'draft','self_review':{'lab_type':body.lab_type},'submitted_at':None}
    if rows: await db_patch('practice_submissions', {'id':f"eq.{rows[0]['id']}"},payload)
    else: await db_insert('practice_submissions', {'user_id':user['id'],'course_version_id':body.course_version_id,'lesson_key':body.lesson_key,'block_id':body.block_id,**payload})
    return {'saved':True,'status':'draft','updated_at':iso()}

SQL_RUNNER_SEMAPHORE = asyncio.Semaphore(2)
SQL_RUNNER_QUEUE_TIMEOUT_SECONDS = 6.0
SQL_RUNNER_EXECUTION_TIMEOUT_SECONDS = 9.0


async def execute_isolated_postgres(dataset_sql: str, query: str) -> dict[str,Any]:
    """Run one read-only SQL task in a short-lived, isolated PGlite process.

    Limit concurrent processes so a small cloud instance cannot be exhausted by
    multiple expensive student queries. Always terminate the child process when
    a request times out or is cancelled.
    """
    runner = PLATFORM_DIR / 'backend' / 'app' / 'sql_runner.mjs'
    payload = json.dumps({'datasetSql':dataset_sql,'query':query})
    try:
        await asyncio.wait_for(SQL_RUNNER_SEMAPHORE.acquire(), timeout=SQL_RUNNER_QUEUE_TIMEOUT_SECONDS)
    except asyncio.TimeoutError as exc:
        raise HTTPException(429,'SQL sandbox сейчас занят. Подожди немного и повтори запрос.') from exc

    process = None
    try:
        try:
            process = await asyncio.create_subprocess_exec(
                'node', str(runner), stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await asyncio.wait_for(
                process.communicate(payload.encode('utf-8')),
                timeout=SQL_RUNNER_EXECUTION_TIMEOUT_SECONDS
            )
        except FileNotFoundError as exc:
            raise HTTPException(503,'PostgreSQL sandbox runtime не установлен на сервере.') from exc
        except asyncio.TimeoutError as exc:
            if process is not None and process.returncode is None:
                process.kill()
                await process.wait()
            raise HTTPException(422,'Запрос превысил лимит времени выполнения.') from exc
        except asyncio.CancelledError:
            if process is not None and process.returncode is None:
                process.kill()
                await process.wait()
            raise
        if process.returncode != 0:
            # Do not expose runtime paths or full stderr to the learner.
            raise HTTPException(503,'Не удалось запустить изолированный PostgreSQL sandbox.')
        try:
            result=json.loads(stdout.decode('utf-8'))
        except Exception as exc:
            raise HTTPException(503,'PostgreSQL sandbox вернул некорректный ответ.') from exc
        if result.get('error'):
            raise HTTPException(422,str(result['error'])[:280])
        return result
    finally:
        SQL_RUNNER_SEMAPHORE.release()

@app.post('/api/labs/sql/run')
async def run_sql_lab(body: SQLRunBody,user: dict[str,Any]=Depends(current_user)):
    membership,_,_=await require_version_access(user,body.course_version_id)
    lesson=await find_lesson(body.course_version_id,body.lesson_key,user['id']); block=find_block(lesson,body.block_id)
    if block['type']!='sql_lab': raise HTTPException(400,'Этот блок не является SQL Lab.')
    query=body.query.strip()
    if not query or len(query)>settings.max_sql_length: raise HTTPException(400,'SQL-запрос пуст или слишком длинный.')
    normalized=query.rstrip(';').strip()
    if ';' in normalized or not re.match(r'^(select|with)\b',normalized,re.I):
        raise HTTPException(400,'В учебном SQL Lab разрешён только один SELECT или WITH-запрос.')
    forbidden=re.compile(r'\b(insert|update|delete|merge|replace|create|alter|drop|truncate|grant|revoke|copy|call|do|prepare|execute|deallocate|listen|notify|vacuum|analyze|refresh|comment|pg_read_file|pg_write_file|lo_import|lo_export|dblink|postgres_fdw|file_fdw)\b',re.I)
    if forbidden.search(normalized): raise HTTPException(400,'Команда не разрешена в безопасной read-only среде.')
    asset_id=block['payload'].get('dataset_id')
    assets=await db_select('course_assets', {'select':'content_text','course_version_id':f'eq.{body.course_version_id}','asset_key':f'eq.{asset_id}','limit':'1'})
    if not assets or not assets[0].get('content_text'): raise HTTPException(500,'Учебный dataset не найден.')
    ref=block.get('grader_ref')
    graders=await db_select('course_assessments', {'select':'protected_data','course_version_id':f'eq.{body.course_version_id}','assessment_ref':f'eq.{ref}','limit':'1'})
    if not graders: raise HTTPException(500,'SQL grader не найден.')
    # Query is independently executed by the server in a fresh PGlite/PostgreSQL
    # database loaded only with the lesson's dataset; production Supabase is never attached.
    result=await execute_isolated_postgres(assets[0]['content_text'],normalized)
    columns=result['columns']; result_rows=result['rows']
    expected=graders[0]['protected_data'].get('expected_rows',[])
    def normal(v):
        if isinstance(v,float): return round(v,6)
        return v
    actual_norm=sorted([tuple(normal(v) for v in r) for r in result_rows],key=lambda x:repr(x))
    expected_norm=sorted([tuple(normal(v) for v in r) for r in expected],key=lambda x:repr(x))
    passed=actual_norm==expected_norm
    await db_insert('lab_attempts', {'user_id':user['id'],'course_version_id':body.course_version_id,'lesson_key':body.lesson_key,'block_id':body.block_id,'lab_type':'sql','source_text':query,'result_summary':{'columns':columns,'rows':result_rows[:200],'row_count':len(result_rows)},'passed':passed})
    if passed:
        exists=await db_select('block_progress', {'select':'id','user_id':f"eq.{user['id']}",'course_version_id':f'eq.{body.course_version_id}','lesson_key':f'eq.{body.lesson_key}','block_id':f'eq.{body.block_id}','limit':'1'})
        if not exists:
            await db_insert('block_progress', {'user_id':user['id'],'course_version_id':body.course_version_id,'lesson_key':body.lesson_key,'block_id':body.block_id,'status':'completed','completed_at':iso()})
        await award_xp(user['id'],membership['organization_id'],f"sql:{body.course_version_id}:{body.lesson_key}:{body.block_id}",'sql_challenge_passed',12,{'row_count':len(result_rows)})
    return {'columns':columns,'rows':result_rows,'row_count':len(result_rows),'passed':passed,'feedback':'Запрос вернул ожидаемый результат.' if passed else 'Запрос выполнился, но результат пока не совпадает с ожидаемым. Проверь фильтры, JOIN, группировку и сортировку.'}

def validate_bpmn_document(xml: str, required_elements: list[str], min_flows: int) -> tuple[dict[str,int],list[str],bool]:
    try:
        root=ET.fromstring(xml)
    except ET.ParseError as exc:
        raise HTTPException(422,f'XML не удалось разобрать: {str(exc)[:180]}') from exc
    local=lambda tag: tag.split('}',1)[-1]
    if local(root.tag)!='definitions':
        raise HTTPException(422,'Корневым элементом BPMN должен быть definitions.')
    tags=[local(node.tag) for node in root.iter()]
    element_counts={tag:tags.count(tag) for tag in ('startEvent','endEvent','task','userTask','serviceTask','scriptTask','manualTask','businessRuleTask','sendTask','receiveTask','callActivity','subProcess','exclusiveGateway','parallelGateway','inclusiveGateway','eventBasedGateway','complexGateway','sequenceFlow','participant','lane')}
    ids:dict[str,str]={}
    duplicate_ids=[]
    for node in root.iter():
        element_id=node.attrib.get('id')
        if not element_id:
            continue
        if element_id in ids:
            duplicate_ids.append(element_id)
        ids[element_id]=local(node.tag)
    flow_node_types={'startEvent','endEvent','task','userTask','serviceTask','scriptTask','manualTask','businessRuleTask','sendTask','receiveTask','callActivity','subProcess','exclusiveGateway','parallelGateway','inclusiveGateway','eventBasedGateway','complexGateway','intermediateCatchEvent','intermediateThrowEvent','boundaryEvent'}
    flow_nodes={node.attrib['id']:node for node in root.iter() if local(node.tag) in flow_node_types and node.attrib.get('id')}
    incoming:dict[str,int]={key:0 for key in flow_nodes}
    outgoing:dict[str,int]={key:0 for key in flow_nodes}
    findings=[]
    if duplicate_ids:
        findings.append('Обнаружены повторяющиеся BPMN ID: '+', '.join(sorted(set(duplicate_ids))[:8])+'.')
    flows=[node for node in root.iter() if local(node.tag)=='sequenceFlow']
    for flow in flows:
        flow_id=flow.attrib.get('id','(без ID)')
        source=flow.attrib.get('sourceRef')
        target=flow.attrib.get('targetRef')
        if not source or source not in flow_nodes:
            findings.append(f'Sequence Flow {flow_id}: sourceRef не указывает на существующий BPMN flow node.')
        else:
            outgoing[source]=outgoing.get(source,0)+1
        if not target or target not in flow_nodes:
            findings.append(f'Sequence Flow {flow_id}: targetRef не указывает на существующий BPMN flow node.')
        else:
            incoming[target]=incoming.get(target,0)+1
    for node_id,node in flow_nodes.items():
        kind=local(node.tag)
        if kind=='startEvent' and incoming.get(node_id,0)>0:
            findings.append(f'Start Event {node_id} не должен иметь входящий Sequence Flow.')
        if kind=='endEvent' and outgoing.get(node_id,0)>0:
            findings.append(f'End Event {node_id} не должен иметь исходящий Sequence Flow.')
    missing=[]
    for element in required_elements:
        count=element_counts.get(element,0)
        if element=='task':
            count=sum(element_counts.get(kind,0) for kind in ('task','userTask','serviceTask','scriptTask','manualTask','businessRuleTask','sendTask','receiveTask'))
        if count<1:
            missing.append(element)
    if missing:
        findings.append('Не хватает элементов: '+', '.join(missing)+'.')
    if element_counts['sequenceFlow']<min_flows:
        findings.append(f'Добавь хотя бы {min_flows} Sequence Flow.')
    if element_counts['startEvent']<1 or element_counts['endEvent']<1:
        findings.append('Модель должна иметь Start Event и End Event.')
    valid=not findings
    if valid:
        findings.append('Структурная проверка пройдена. Теперь проверь семантику процесса и альтернативные сценарии по rubric.')
    return element_counts,findings,valid


@app.post('/api/labs/bpmn/submit')
async def submit_bpmn(body: BPMNSubmitBody,user: dict[str,Any]=Depends(current_user)):
    membership,_,_=await require_version_access(user,body.course_version_id)
    lesson=await find_lesson(body.course_version_id,body.lesson_key,user['id']); block=find_block(lesson,body.block_id)
    if block['type']!='bpmn_lab': raise HTTPException(400,'Этот блок не является BPMN Lab.')
    if len(body.xml.encode('utf-8'))>settings.max_bpmn_bytes: raise HTTPException(413,'BPMN XML превышает допустимый размер 1 МБ.')
    if re.search(r'<!DOCTYPE|<!ENTITY',body.xml,re.I): raise HTTPException(400,'DTD и XML entities запрещены.')
    grader_rows=await db_select('course_assessments', {'select':'protected_data','course_version_id':f'eq.{body.course_version_id}','assessment_ref':f"eq.{block.get('grader_ref','')}",'limit':'1'}) if block.get('grader_ref') else []
    grader=grader_rows[0]['protected_data'] if grader_rows else {}
    required=grader.get('required_elements') or block['payload'].get('required_elements',[])
    min_flows=int(grader.get('min_sequence_flows',1))
    counts,findings,valid=validate_bpmn_document(body.xml,required,min_flows)
    await db_insert('lab_attempts', {'user_id':user['id'],'course_version_id':body.course_version_id,'lesson_key':body.lesson_key,'block_id':body.block_id,'lab_type':'bpmn','source_text':body.xml,'result_summary':{'counts':counts,'findings':findings},'passed':valid})
    if valid:
        exists=await db_select('block_progress', {'select':'id','user_id':f"eq.{user['id']}",'course_version_id':f'eq.{body.course_version_id}','lesson_key':f'eq.{body.lesson_key}','block_id':f'eq.{body.block_id}','limit':'1'})
        if not exists:
            await db_insert('block_progress', {'user_id':user['id'],'course_version_id':body.course_version_id,'lesson_key':body.lesson_key,'block_id':body.block_id,'status':'completed','completed_at':iso()})
        await award_xp(user['id'],membership['organization_id'],f"bpmn:{body.course_version_id}:{body.lesson_key}:{body.block_id}",'bpmn_structural_check_passed',12,counts)
    return {'passed':valid,'counts':counts,'findings':findings,'note':'Автоматическая проверка подтверждает XML и базовую структуру, но не оценивает полноту и бизнес-корректность процесса.'}

@app.post('/api/lessons/complete')
async def complete_lesson(body: BlockProgressBody,user: dict[str,Any]=Depends(current_user)):
    membership,_,_=await require_version_access(user,body.course_version_id)
    lesson=await find_lesson(body.course_version_id,body.lesson_key,user['id'])
    blocks=lesson['lesson_content'].get('blocks',[])
    progress=await db_select('block_progress', {'select':'block_id','user_id':f"eq.{user['id']}",'course_version_id':f'eq.{body.course_version_id}','lesson_key':f'eq.{body.lesson_key}'})
    complete_ids={p['block_id'] for p in progress}
    attempts=await db_select('checkpoint_attempts', {'select':'block_id,correct','user_id':f"eq.{user['id']}",'course_version_id':f'eq.{body.course_version_id}','lesson_key':f'eq.{body.lesson_key}'})
    passing={a['block_id'] for a in attempts if a['correct']}
    submissions=await db_select('practice_submissions', {'select':'block_id,status','user_id':f"eq.{user['id']}",'course_version_id':f'eq.{body.course_version_id}','lesson_key':f'eq.{body.lesson_key}'})
    submitted={s['block_id'] for s in submissions if s['status'] in {'submitted','reviewed'}}
    labs=await db_select('lab_attempts', {'select':'block_id,passed','user_id':f"eq.{user['id']}",'course_version_id':f'eq.{body.course_version_id}','lesson_key':f'eq.{body.lesson_key}'})
    passed_labs={x['block_id'] for x in labs if x['passed']}
    missing=[]
    for b in blocks:
        kind=b['type']
        if kind in {'rich_text','heading','callout','worked_example','diagram','code_sample','accordion','tabs','glossary','recap'} and b['id'] not in complete_ids: missing.append(b['id'])
        elif kind in {'single_choice','multi_select','true_false','matching','ordering'} and b['id'] not in passing: missing.append(b['id'])
        elif kind=='practice_submission' and b['id'] not in submitted: missing.append(b['id'])
        elif kind in {'sql_lab','bpmn_lab','api_mock_lab'} and b['id'] not in passed_labs: missing.append(b['id'])
    if missing: raise HTTPException(409,{'message':'Урок ещё не завершён. Выполни обязательные блоки.','missing_block_ids':missing})
    existing=await db_select('lesson_progress', {'select':'id,status','user_id':f"eq.{user['id']}",'course_version_id':f'eq.{body.course_version_id}','lesson_key':f'eq.{body.lesson_key}','limit':'1'})
    if existing:
        await db_patch('lesson_progress', {'id':f"eq.{existing[0]['id']}"}, {'status':'completed','completed_at':iso()})
    else:
        await db_insert('lesson_progress', {'user_id':user['id'],'course_version_id':body.course_version_id,'lesson_key':body.lesson_key,'status':'completed','completed_at':iso()})
    await award_xp(user['id'],membership['organization_id'],f"lesson:{body.course_version_id}:{body.lesson_key}",'lesson_completed',20,{})
    return {'completed':True,'lesson_key':body.lesson_key,'xp':20}

async def ensure_course_lessons_completed(user_id: str, version_id: str) -> None:
    lessons=await db_select('course_lessons', {'select':'lesson_key','course_version_id':f'eq.{version_id}'})
    completed=await db_select('lesson_progress', {'select':'lesson_key','course_version_id':f'eq.{version_id}','user_id':f'eq.{user_id}','status':'eq.completed'})
    if len(completed)<len(lessons):
        raise HTTPException(409,{'message':'Сначала заверши все обязательные уроки курса.','completed_lessons':len(completed),'total_lessons':len(lessons)})

@app.get('/api/courses/{slug}/exam')
async def get_exam(slug: str,user: dict[str,Any]=Depends(current_user)):
    _,course,version=await course_context(user,slug)
    await ensure_course_lessons_completed(user['id'],version['id'])
    exam=version['manifest_public'].get('final_assessment')
    if not exam: raise HTTPException(404,'У курса пока нет итогового экзамена.')
    return exam

@app.post('/api/courses/{slug}/exam/submit')
async def submit_exam(slug: str,body: ExamSubmitBody,user: dict[str,Any]=Depends(current_user)):
    membership,course,version=await course_context(user,slug)
    await ensure_course_lessons_completed(user['id'],version['id'])
    exam=version['manifest_public'].get('final_assessment')
    if not exam: raise HTTPException(404,'У курса пока нет экзамена.')
    key_rows=await db_select('course_assessments', {'select':'protected_data','course_version_id':f"eq.{version['id']}",'assessment_ref':f"eq.{exam['assessment_ref']}",'limit':'1'})
    if not key_rows: raise HTTPException(500,'Ключ итогового экзамена не найден.')
    key_map={q['id']:q for q in key_rows[0]['protected_data']['questions']}
    if set(body.answers)!=set(key_map): raise HTTPException(400,'Ответь на все вопросы итогового экзамена.')
    details=[]; score=0
    public_map={q['id']:q for q in exam['questions']}
    for qid,secret in key_map.items():
        correct=str(body.answers[qid])==str(secret['correct_option_id'])
        score+=int(correct)
        details.append({'question_id':qid,'correct':correct,'explanation':secret.get('explanation',''),'correct_option_id':secret['correct_option_id']})
    total=len(key_map); percent=round(score/max(total,1)*100); passed=percent>=int(exam.get('pass_threshold',80))
    await db_insert('course_exam_attempts', {'user_id':user['id'],'course_version_id':version['id'],'score':score,'total':total,'passed':passed,'answers':body.answers,'result_details':details})
    if passed:
        await award_xp(user['id'],membership['organization_id'],f"exam:{version['id']}",'course_exam_passed',50,{'score':score,'total':total})
        lessons=await db_select('course_lessons', {'select':'lesson_key','course_version_id':f"eq.{version['id']}"})
        completed=await db_select('lesson_progress', {'select':'lesson_key','course_version_id':f"eq.{version['id']}",'user_id':f"eq.{user['id']}",'status':'eq.completed'})
        if len(completed)==len(lessons):
            await db_patch('enrollments', {'course_version_id':f"eq.{version['id']}",'user_id':f"eq.{user['id']}"}, {'status':'completed','completed_at':iso()})
    return {'score':score,'total':total,'percent':percent,'passed':passed,'pass_threshold':int(exam.get('pass_threshold',80)),'results':details}

@app.get('/api/progress/summary')
async def progress_summary(user: dict[str,Any]=Depends(current_user)):
    membership=await require_membership(user)
    courses=await db_select('courses', {'select':'id,slug,title,active_version_id','organization_id':f"eq.{membership['organization_id']}"})
    total_lessons=completed=0; course_stats=[]
    for course in courses:
        if not course.get('active_version_id'): continue
        if membership['role'] not in {'owner','organization_admin'}:
            enrolled=await db_select('enrollments', {'select':'id','course_version_id':f"eq.{course['active_version_id']}",'user_id':f"eq.{user['id']}",'status':'eq.active','limit':'1'})
            if not enrolled: continue
        lessons=await db_select('course_lessons', {'select':'lesson_key','course_version_id':f"eq.{course['active_version_id']}"})
        done=await db_select('lesson_progress', {'select':'lesson_key','course_version_id':f"eq.{course['active_version_id']}",'user_id':f"eq.{user['id']}",'status':'eq.completed'})
        total_lessons+=len(lessons); completed+=len(done)
        course_stats.append({'slug':course['slug'],'title':course['title'],'total':len(lessons),'completed':len(done)})
    xp=await db_select('xp_ledger', {'select':'xp','user_id':f"eq.{user['id']}" ,'organization_id':f"eq.{membership['organization_id']}"})
    return {'total_lessons':total_lessons,'completed_lessons':completed,'progress_percent':round(completed/max(total_lessons,1)*100),'xp':sum(x['xp'] for x in xp),'courses':course_stats}

@app.post('/api/admin/invitations')
async def invite_student(body: InviteBody,request: Request,user: dict[str,Any]=Depends(current_user)):
    membership=await require_owner(user)
    email=safe_email(str(body.email))
    existing_pending=await db_select('invitations', {'select':'id,status,expires_at','organization_id':f"eq.{membership['organization_id']}",'email':f'eq.{email}','status':'eq.pending','limit':'1'})
    if existing_pending:
        raise HTTPException(409,'Для этого email уже существует ожидающее приглашение.')
    if not settings.service_key: raise HTTPException(503,'Для отправки приглашений нужен серверный Supabase Secret/Service Role key.')
    redirect=settings.app_url or str(request.base_url).rstrip('/')
    invite_url=f"auth/invite?redirect_to={quote(redirect+'/auth/callback',safe='')}"
    try:
        invited=await gateway.request('POST',invite_url,data={'email':email,'data':{'name':body.display_name,'careeros_role':'student'}},admin=True)
    except HTTPException as exc:
        if exc.status_code==502: raise HTTPException(409,'Supabase не отправил приглашение. Проверь, не существует ли уже пользователь с этим email, SMTP и redirect URLs.')
        raise
    invited_user=invited.get('user') or invited
    invite_user_id=invited_user.get('id')
    if not invite_user_id: raise HTTPException(502,'Supabase не вернул идентификатор приглашённого пользователя.')
    expires=utcnow()+timedelta(seconds=settings.invite_ttl_seconds)
    try:
        await db_insert('organization_memberships', {'organization_id':membership['organization_id'],'user_id':invite_user_id,'role':'student','status':'pending','invited_by':user['id']})
        invitation=(await db_insert('invitations', {'organization_id':membership['organization_id'],'user_id':invite_user_id,'email':email,'role':'student','status':'pending','invited_by':user['id'],'expires_at':expires.isoformat()}))[0]
    except Exception as exc:
        # Compensate the Supabase Auth invite if the platform records could not
        # be created. The just-sent invite link is invalidated with the user.
        try:
            await gateway.request('DELETE', f"auth/admin/users/{invite_user_id}", admin=True)
        except Exception:
            pass
        if isinstance(exc, HTTPException):
            raise
        raise HTTPException(502,'Не удалось сохранить приглашение в академии. Повтори отправку.') from exc
    await audit(membership['organization_id'],user['id'],'student.invited','invitation',invitation['id'],{'email':email})
    return {'invitation_id':invitation['id'],'email':email,'status':'pending','expires_at':expires.isoformat(),'message':'Приглашение отправлено через Supabase Auth.'}

@app.get('/api/admin/students')
async def admin_students(user: dict[str,Any]=Depends(current_user)):
    membership=await require_owner(user)
    rows=await db_select('organization_memberships', {'select':'id,user_id,role,status,joined_at,created_at','organization_id':f"eq.{membership['organization_id']}",'order':'created_at.desc'})
    results=[]
    for row in rows:
        profile=await db_select('profiles', {'select':'email,display_name','id':f"eq.{row['user_id']}",'limit':'1'})
        email=profile[0]['email'] if profile else ''
        name=profile[0]['display_name'] if profile else ''
        invite=await db_select('invitations', {'select':'status,expires_at','organization_id':f"eq.{membership['organization_id']}",'user_id':f"eq.{row['user_id']}",'order':'created_at.desc','limit':'1'})
        results.append({**row,'email':email,'display_name':name,'invitation':invite[0] if invite else None})
    return results

@app.get('/api/admin/students/{student_id}/progress')
async def admin_student_progress(student_id: str,user: dict[str,Any]=Depends(current_user)):
    membership=await require_owner(user)
    member=await db_select('organization_memberships', {'select':'id,role,status','organization_id':f"eq.{membership['organization_id']}",'user_id':f'eq.{student_id}','limit':'1'})
    if not member or member[0]['role']!='student': raise HTTPException(404,'Студент не найден.')
    courses=await db_select('courses', {'select':'id,slug,title,active_version_id','organization_id':f"eq.{membership['organization_id']}"})
    stats=[]
    for course in courses:
        version_id=course.get('active_version_id')
        if not version_id: continue
        lessons=await db_select('course_lessons', {'select':'lesson_key,title','course_version_id':f'eq.{version_id}'})
        done=await db_select('lesson_progress', {'select':'lesson_key,completed_at','course_version_id':f'eq.{version_id}','user_id':f'eq.{student_id}','status':'eq.completed'})
        # Only submitted work is visible to the Owner. Even draft counts are
        # private learner activity and are deliberately excluded from this API.
        practice=await db_select('practice_submissions', {'select':'lesson_key,status,submitted_at','course_version_id':f'eq.{version_id}','user_id':f'eq.{student_id}','status':'in.(submitted,reviewed,changes_requested)'})
        stats.append({'course':course['title'],'slug':course['slug'],'completed_lessons':len(done),'total_lessons':len(lessons),'practice_submissions':len(practice)})
    # Restrict exam history to this organization's active course versions. A
    # student may later belong to multiple tenants; cross-tenant exam history
    # must never leak through an Owner progress view.
    attempts=[]
    for course in courses:
        version_id=course.get('active_version_id')
        if version_id:
            attempts.extend(await db_select('course_exam_attempts', {
                'select':'course_version_id,score,total,passed,created_at',
                'user_id':f'eq.{student_id}','course_version_id':f'eq.{version_id}',
                'order':'created_at.desc'
            }))
    # Private lesson notes and unsent drafts are intentionally omitted.
    return {'student_id':student_id,'courses':stats,'exam_attempts':attempts}

@app.get('/api/admin/submissions')
async def admin_submissions(user: dict[str,Any]=Depends(current_user)):
    membership=await require_owner(user)
    # Work visible to owner; private learner notes are not queried.
    courses=await db_select('courses', {'select':'id,active_version_id','organization_id':f"eq.{membership['organization_id']}"})
    versions=[c['active_version_id'] for c in courses if c.get('active_version_id')]
    all_rows=[]
    for version_id in versions:
        rows=await db_select('practice_submissions', {'select':'id,user_id,course_version_id,lesson_key,block_id,submission_text,status,submitted_at,updated_at','course_version_id':f'eq.{version_id}','status':'in.(submitted,reviewed,changes_requested)','order':'submitted_at.desc','limit':'100'})
        all_rows.extend(rows)
    for row in all_rows:
        profile=await db_select('profiles', {'select':'email,display_name','id':f"eq.{row['user_id']}",'limit':'1'})
        row['student']=profile[0] if profile else {'email':'','display_name':''}
    return all_rows

@app.post('/api/admin/packages/import')
async def admin_import_package(file: UploadFile=File(...),user: dict[str,Any]=Depends(current_user)):
    membership=await require_owner(user)
    if not file.filename or not file.filename.lower().endswith('.zip'):
        raise HTTPException(415,'Загрузи ZIP-архив Course Package.')
    raw=await file.read(settings.max_package_bytes+1)
    if len(raw)>settings.max_package_bytes: raise HTTPException(413,'Архив слишком большой.')
    result=await import_validated_package(membership['organization_id'],user['id'],raw,publish=False)
    return result

@app.post('/api/admin/courses/{course_version_id}/publish')
async def publish_course(course_version_id: str,user: dict[str,Any]=Depends(current_user)):
    membership=await require_owner(user)
    versions=await db_select('course_versions', {'select':'id,course_id,status,package_version','id':f'eq.{course_version_id}','limit':'1'})
    if not versions: raise HTTPException(404,'Версия курса не найдена.')
    version=versions[0]
    course=await db_select('courses', {'select':'id,organization_id','id':f"eq.{version['course_id']}",'limit':'1'})
    if not course or course[0]['organization_id']!=membership['organization_id']: raise HTTPException(404,'Курс не найден в этой академии.')
    if version['status']=='archived':
        raise HTTPException(409,'Архивную версию нельзя опубликовать. Импортируй её как новую версию пакета.')
    already_published=version['status']=='published'
    if not already_published:
        await db_patch('course_versions', {'id':f'eq.{course_version_id}'}, {'status':'published','published_at':iso()})
    # Idempotently reconcile active pointer and enrollments if a previous request
    # was interrupted between these writes.
    await db_patch('courses', {'id':f"eq.{version['course_id']}"}, {'active_version_id':course_version_id})
    members=await db_select('organization_memberships', {'select':'user_id','organization_id':f"eq.{membership['organization_id']}",'status':'eq.active'})
    existing=await db_select('enrollments', {'select':'user_id','course_version_id':f'eq.{course_version_id}'})
    existing_users={row['user_id'] for row in existing}
    missing=[{'organization_id':membership['organization_id'],'course_id':version['course_id'],'course_version_id':course_version_id,'user_id':m['user_id'],'status':'active'} for m in members if m['user_id'] not in existing_users]
    if missing: await db_insert('enrollments', missing)
    await audit(membership['organization_id'],user['id'],'course.version.published','course_version',course_version_id)
    return {'status':'published','course_version_id':course_version_id,'already_published':already_published}

@app.get('/api/admin/courses/versions/{course_version_id}/preview')
async def preview_course_package(course_version_id: str,user: dict[str,Any]=Depends(current_user)):
    membership=await require_owner(user)
    versions=await db_select('course_versions', {'select':'id,course_id,status,package_version,manifest_public','id':f'eq.{course_version_id}','limit':'1'})
    if not versions: raise HTTPException(404,'Версия курса не найдена.')
    version=versions[0]
    course=await db_select('courses', {'select':'organization_id,slug,title','id':f"eq.{version['course_id']}",'limit':'1'})
    if not course or course[0]['organization_id']!=membership['organization_id']: raise HTTPException(404,'Курс не найден в этой академии.')
    lessons=await db_select('course_lessons', {'select':'lesson_key,title,sort_order,lesson_content','course_version_id':f'eq.{course_version_id}','order':'sort_order.asc'})
    # Preview deliberately uses the same public payload as the student Course Player.
    return {'course':course[0],'version':{k:version[k] for k in ('id','status','package_version')},'manifest':version['manifest_public'],'lessons':[{'lesson_key':x['lesson_key'],'title':x['title'],'content':x['lesson_content']} for x in lessons]}

@app.get('/api/admin/packages')
async def admin_packages(user: dict[str,Any]=Depends(current_user)):
    membership=await require_owner(user)
    courses=await db_select('courses', {'select':'id,slug,title,active_version_id','organization_id':f"eq.{membership['organization_id']}",'order':'title.asc'})
    out=[]
    for c in courses:
        versions=await db_select('course_versions', {'select':'id,package_id,package_version,status,created_at,published_at','course_id':f"eq.{c['id']}",'order':'created_at.desc'})
        out.append({**c,'versions':versions})
    return out

@app.get('/api/labs/sql/datasets/{course_version_id}/{lesson_key}/{block_id}')
async def sql_dataset(course_version_id: str,lesson_key: str,block_id: str,user: dict[str,Any]=Depends(current_user)):
    await require_version_access(user,course_version_id)
    lesson=await find_lesson(course_version_id,lesson_key,user['id'])
    block=find_block(lesson,block_id)
    if block['type']!='sql_lab' or block.get('payload',{}).get('dataset_id') is None:
        raise HTTPException(400,'Учебный dataset не относится к этому SQL Lab.')
    dataset_id=block['payload']['dataset_id']
    rows=await db_select('course_assets', {'select':'content_text','course_version_id':f'eq.{course_version_id}','asset_key':f'eq.{dataset_id}','limit':'1'})
    if not rows or rows[0]['content_text'] is None: raise HTTPException(404,'Учебный набор данных не найден.')
    return {'sql':rows[0]['content_text'],'dataset_id':dataset_id}

@app.get('/api/progress/xp')
async def xp_history(user: dict[str,Any]=Depends(current_user)):
    membership=await require_membership(user)
    rows=await db_select('xp_ledger', {'select':'event_key,event_type,xp,metadata,created_at','user_id':f"eq.{user['id']}",'organization_id':f"eq.{membership['organization_id']}",'order':'created_at.desc','limit':'100'})
    return {'total':sum(r['xp'] for r in rows),'events':rows}

@app.get('/api/health/ready')
async def ready():
    if not settings.configured: raise HTTPException(503,'Cloud configuration incomplete')
    try:
        await gateway.select('organizations', {'select':'id','limit':'1'}, admin=True)
    except HTTPException as exc:
        raise HTTPException(503,'Supabase connection or migrations are not ready.') from exc
    return {'status':'ready','database':'connected'}

@app.get('/{full_path:path}')
async def spa_fallback(full_path: str):
    # API misses must remain real 404s; only browser routes fall back to index.html.
    if full_path.startswith('api/') or full_path.startswith('assets/'):
        raise HTTPException(404,'Not found')
    index=STATIC_DIR/'index.html'
    if not index.exists(): raise HTTPException(503,'Frontend build is missing. Run npm run build.')
    return FileResponse(index)
