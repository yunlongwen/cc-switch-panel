"""Persist successful discovery separately from providers and their credentials."""
import hashlib
import json
import tomllib


def catalog_scope(cfg):
    doc = tomllib.loads(cfg.get('config') or '')
    provider = doc.get('model_provider', '')
    route = doc.get('model_providers', {}).get(provider, {})
    # Model choice and connection labels do not change an account's directory.
    source = {'provider': provider, 'route': {k: v for k, v in route.items() if k != 'name'},
              'openai_base_url': doc.get('openai_base_url'), 'auth': cfg.get('auth')}
    return hashlib.sha256(json.dumps(source, sort_keys=True).encode()).hexdigest()


def read_catalog(con, pid, cfg):
    if not con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='panel_model_catalog'").fetchone():
        return None
    row = con.execute("SELECT models,updated_at FROM panel_model_catalog WHERE app_type='codex' AND provider_id=? AND scope=?",
                      (pid, catalog_scope(cfg))).fetchone()
    if not row:
        return None
    try:
        models = json.loads(row['models'])
    except (TypeError, ValueError):
        return None
    if not isinstance(models, list) or not all(isinstance(model, str) and model.strip() for model in models):
        return None
    return {'models': models, 'updated_at': row['updated_at']}


def write_catalog(con, pid, cfg, models, updated_at):
    con.execute('''CREATE TABLE IF NOT EXISTS panel_model_catalog (
        app_type TEXT NOT NULL, provider_id TEXT NOT NULL, scope TEXT NOT NULL,
        models TEXT NOT NULL, updated_at INTEGER NOT NULL,
        PRIMARY KEY(app_type, provider_id))''')
    con.execute('''INSERT INTO panel_model_catalog VALUES('codex',?,?,?,?)
        ON CONFLICT(app_type,provider_id) DO UPDATE SET
        scope=excluded.scope,models=excluded.models,updated_at=excluded.updated_at''',
                (pid, catalog_scope(cfg), json.dumps(models, ensure_ascii=False), updated_at))
