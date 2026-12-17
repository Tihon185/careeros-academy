from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")

@dataclass(frozen=True)
class Settings:
    supabase_url: str = os.getenv('SUPABASE_URL','').rstrip('/')
    publishable_key: str = os.getenv('SUPABASE_PUBLISHABLE_KEY','') or os.getenv('SUPABASE_ANON_KEY','')
    service_key: str = os.getenv('SUPABASE_SECRET_KEY','') or os.getenv('SUPABASE_SERVICE_ROLE_KEY','')
    owner_email: str = os.getenv('CAREEROS_OWNER_EMAIL','').strip().lower()
    organization_name: str = os.getenv('CAREEROS_ORG_NAME','CareerOS Academy').strip()
    app_url: str = os.getenv('APP_URL','').rstrip('/')
    invite_ttl_seconds: int = int(os.getenv('INVITE_TTL_SECONDS','3600'))
    max_package_bytes: int = int(os.getenv('MAX_PACKAGE_BYTES', str(15*1024*1024)))
    max_sql_length: int = int(os.getenv('MAX_SQL_LENGTH','10000'))
    max_bpmn_bytes: int = int(os.getenv('MAX_BPMN_BYTES', str(1*1024*1024)))
    environment: str = os.getenv('ENVIRONMENT','development')

    @property
    def configured(self) -> bool:
        return bool(self.supabase_url and self.publishable_key and self.service_key and self.owner_email)

settings = Settings()
