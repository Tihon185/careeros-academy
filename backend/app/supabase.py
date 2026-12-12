from __future__ import annotations
import json
from typing import Any
from urllib.parse import urlencode
import httpx
from fastapi import HTTPException
from .config import settings

TIMEOUT = httpx.Timeout(12.0, connect=5.0)

class SupabaseGateway:
    def __init__(self):
        self.base = settings.supabase_url

    def _headers(self, token: str | None = None, admin: bool = False, prefer: str | None = None) -> dict[str,str]:
        key = settings.service_key if admin else settings.publishable_key
        headers = {'apikey': key, 'Content-Type': 'application/json'}
        if token:
            # User access tokens are JWTs and must be passed as Bearer tokens.
            headers['Authorization'] = f'Bearer {token}'
        elif admin and settings.service_key and not settings.service_key.startswith('sb_secret_'):
            # Legacy service_role keys are JWTs. New sb_secret_* keys are NOT JWTs;
            # Supabase requires them only in apikey, otherwise gateway returns Invalid JWT.
            headers['Authorization'] = f'Bearer {settings.service_key}'
        if prefer:
            headers['Prefer'] = prefer
        return headers

    async def auth_user(self, access_token: str) -> dict[str,Any]:
        if not settings.supabase_url or not settings.publishable_key:
            raise HTTPException(503, 'Supabase Auth не настроен.')
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT) as client:
                resp = await client.get(f'{self.base}/auth/v1/user', headers=self._headers(access_token))
        except httpx.HTTPError as exc:
            raise HTTPException(503, 'Supabase Auth временно недоступен.') from exc
        if resp.status_code != 200:
            raise HTTPException(401, 'Сессия истекла. Войди снова.')
        return resp.json()

    async def request(self, method: str, table_or_path: str, *, params: dict[str,Any] | None = None,
                      data: Any = None, admin: bool = False, token: str | None = None,
                      prefer: str | None = None, raw: bool = False) -> Any:
        if not settings.configured:
            raise HTTPException(503, 'Облачная конфигурация неполная. Проверь SUPABASE_URL, SUPABASE_PUBLISHABLE_KEY, SUPABASE_SECRET_KEY и CAREEROS_OWNER_EMAIL.')
        if table_or_path.startswith('auth/'):
            url = f'{self.base}/auth/v1/{table_or_path[5:]}'
        else:
            url = f'{self.base}/rest/v1/{table_or_path}'
        headers = self._headers(token=token, admin=admin, prefer=prefer)
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT) as client:
                response = await client.request(method, url, params=params, json=data, headers=headers)
        except httpx.TimeoutException as exc:
            raise HTTPException(504, 'Supabase не ответил вовремя. Повтори действие.') from exc
        except httpx.HTTPError as exc:
            raise HTTPException(503, 'Не удалось связаться с Supabase.') from exc
        if response.status_code >= 400:
            detail = 'Ошибка обращения к облачной базе.'
            try:
                payload = response.json()
                detail = payload.get('message') or payload.get('msg') or payload.get('error_description') or payload.get('error') or detail
            except ValueError:
                pass
            # Do not echo SQL, credentials, or raw provider details to client.
            if response.status_code in (401,403):
                raise HTTPException(response.status_code, 'Недостаточно прав для операции.')
            if response.status_code == 409:
                raise HTTPException(409, 'Запись с такими данными уже существует.')
            raise HTTPException(502, f'Ошибка Supabase ({response.status_code}): {str(detail)[:220]}')
        if response.status_code == 204 or not response.content:
            return None
        if raw:
            return response
        try:
            return response.json()
        except ValueError:
            return response.text

    async def select(self, table: str, params: dict[str,Any], *, admin: bool = True, token: str | None = None) -> list[dict[str,Any]]:
        result = await self.request('GET', table, params=params, admin=admin, token=token)
        return result or []

    async def insert(self, table: str, rows: dict[str,Any] | list[dict[str,Any]], *, admin: bool = True, token: str | None = None) -> list[dict[str,Any]]:
        result = await self.request('POST', table, data=rows, admin=admin, token=token, prefer='return=representation')
        return result or []

    async def patch(self, table: str, params: dict[str,Any], data: dict[str,Any], *, admin: bool = True, token: str | None = None) -> list[dict[str,Any]]:
        result = await self.request('PATCH', table, params=params, data=data, admin=admin, token=token, prefer='return=representation')
        return result or []

    async def delete(self, table: str, params: dict[str,Any], *, admin: bool = True, token: str | None = None) -> Any:
        return await self.request('DELETE', table, params=params, admin=admin, token=token, prefer='return=minimal')

gateway = SupabaseGateway()
