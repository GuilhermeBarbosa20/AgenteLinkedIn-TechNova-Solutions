"""Dados de demonstração, espaços separados, reposição, exportação e eliminação de dados."""

from __future__ import annotations

import io
import json
import zipfile
from datetime import date, timedelta

import pytest

from growth_agent.constants import STAGE_ORDER, PostStatus, Workspace
from growth_agent.demo.seed import DEMO_PROSPECTS
from growth_agent.services import data_management
from growth_agent.services.container import build_services
from growth_agent.workspace import database_path, open_workspace, reset_demo


def test_demo_workspace_is_seeded_on_first_open(tmp_path):
    db = open_workspace(tmp_path, Workspace.DEMO)
    sv = build_services(db)
    assert sv.profile.get().name == "TechNova Solutions"
    assert "fictícia" in sv.profile.get().description
    assert sv.prospects.count() == len(DEMO_PROSPECTS) == 10
    assert sv.strategy.active() is not None
    stages = {r.stage for r in sv.crm.rows()}
    assert stages == {s.value for s in STAGE_ORDER}  # oportunidades em todas as fases
    db.dispose()


def test_demo_data_is_fictitious_and_uses_reserved_domains(tmp_path):
    sv = build_services(open_workspace(tmp_path, Workspace.DEMO))
    assert all(r.website.endswith(".example") for r in sv.prospects.rows() if r.website)


def test_demo_dates_are_relative_to_today(tmp_path):
    today = date(2030, 1, 15)
    sv = build_services(open_workspace(tmp_path, Workspace.DEMO, today=today))
    scheduled = sv.content.list(statuses=[PostStatus.SCHEDULED])
    assert scheduled and all(p.planned_date > today for p in scheduled)
    assert all(p.planned_date <= today + timedelta(days=14) for p in sv.content.list() if p.planned_date)


def test_real_workspace_starts_empty_and_is_separate(tmp_path):
    demo = open_workspace(tmp_path, Workspace.DEMO)
    real = open_workspace(tmp_path, Workspace.REAL)
    assert build_services(real).profile.get() is None
    assert database_path(tmp_path, Workspace.DEMO) != database_path(tmp_path, Workspace.REAL)
    demo.dispose()
    real.dispose()


def test_reset_demo_restores_initial_state_and_never_touches_real_data(tmp_path):
    demo = open_workspace(tmp_path, Workspace.DEMO)
    real = open_workspace(tmp_path, Workspace.REAL)
    sv_demo, sv_real = build_services(demo), build_services(real)
    sv_real.prospects.create({"company_name": "Empresa Real"})
    sv_demo.prospects.create({"company_name": "Alteração na demo"})
    assert sv_demo.prospects.count() == 11
    reset_demo(demo)
    assert sv_demo.prospects.count() == 10
    assert sv_real.prospects.count() == 1
    with pytest.raises(ValueError):
        reset_demo(real)


def test_export_json_and_csv_zip(services, prospect):
    payload = json.loads(data_management.export_json(services.db, "Teste"))
    assert payload["tables"]["prospect"][0]["company_name"] == "Metalúrgica Teste, Lda."
    archive = zipfile.ZipFile(io.BytesIO(data_management.export_csv_zip(services.db)))
    assert "prospect.csv" in archive.namelist()
    assert archive.read("prospect.csv").startswith("﻿".encode())


def test_delete_all_data(services, prospect):
    counts = data_management.delete_all(services.db)
    assert counts["prospect"] == 1
    assert services.profile.get() is None
    assert all(n == 0 for n in data_management.table_counts(services.db).values())
