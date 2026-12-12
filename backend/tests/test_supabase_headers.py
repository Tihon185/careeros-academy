from types import SimpleNamespace
import app.supabase as module


def test_new_secret_key_is_not_misused_as_bearer(monkeypatch):
    monkeypatch.setattr(module, 'settings', SimpleNamespace(supabase_url='https://example.supabase.co', service_key='sb_secret_example', publishable_key='sb_publishable_example'))
    headers = module.SupabaseGateway()._headers(admin=True)
    assert headers['apikey'] == 'sb_secret_example'
    assert 'Authorization' not in headers


def test_legacy_service_role_jwt_keeps_bearer_header(monkeypatch):
    monkeypatch.setattr(module, 'settings', SimpleNamespace(supabase_url='https://example.supabase.co', service_key='eyJhbGciOiJIUzI1NiJ9.example.signature', publishable_key='legacy-anon'))
    headers = module.SupabaseGateway()._headers(admin=True)
    assert headers['apikey'].startswith('eyJ')
    assert headers['Authorization'].startswith('Bearer eyJ')


def test_user_jwt_is_passed_as_bearer(monkeypatch):
    monkeypatch.setattr(module, 'settings', SimpleNamespace(supabase_url='https://example.supabase.co', service_key='sb_secret_example', publishable_key='sb_publishable_example'))
    headers = module.SupabaseGateway()._headers(token='user.jwt.token')
    assert headers['Authorization'] == 'Bearer user.jwt.token'
    assert headers['apikey'] == 'sb_publishable_example'
