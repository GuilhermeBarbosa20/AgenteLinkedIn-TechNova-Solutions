"""Integração LinkedIn: ficheiros oficiais exportados, OAuth, publicação (HTTP simulado) e análises."""

from __future__ import annotations

import csv
import io
import time
import zipfile
from datetime import date, timedelta

import pytest
import requests

from growth_agent.accounts.service import AccountService, AuthError
from growth_agent.constants import PostStatus
from growth_agent.linkedin.export_import import (
    LinkedInImportError,
    analytics_template_csv,
    parse_analytics_file,
    parse_date,
    parse_export_zip,
    post_key,
)
from growth_agent.linkedin.flow import complete_callback
from growth_agent.linkedin.oauth import LinkedInAuthError, LinkedInOAuth, LinkedInSettings, LinkedInToken
from growth_agent.linkedin.publisher import LinkedInPublishError, build_payload, publish_text
from growth_agent.services.insights_service import schedule_dates


def _csv(rows: list[list[str]], preamble: str = "") -> str:
    buffer = io.StringIO()
    if preamble:
        buffer.write(preamble)
    csv.writer(buffer).writerows(rows)
    return buffer.getvalue()


def make_export_zip() -> bytes:
    files = {
        "Profile.csv": _csv([["First Name", "Last Name", "Headline", "Summary", "Industry", "Geo Location",
                              "Birth Date", "Address"],
                             ["Ana", "Teste", "Engenheira de dados", "Resumo profissional suficientemente longo.",
                              "Tecnologia", "Porto, Portugal", "1990-01-01", "Rua Privada 1"]]),
        "Positions.csv": _csv([["Company Name", "Title", "Description", "Location", "Started On", "Finished On"],
                               ["Empresa A (fictícia)", "Analista", "Dados", "Porto", "Mar 2020", ""]]),
        "Skills.csv": _csv([["Name"], ["Python"], ["SQL"]]),
        "Connections.csv": _csv([["First Name", "Last Name", "URL", "Email Address", "Company", "Position",
                                  "Connected On"],
                                 ["Rui", "Ligação", "https://www.linkedin.com/in/rui-exemplo", "rui@privado.example",
                                  "Indústria X (fictícia)", "Diretor de Operações", "05 Mar 2024"]],
                                preamble="Notes:\n\"Endereços de email só se autorizados\"\n\n"),
        "Shares.csv": _csv([["Date", "ShareLink", "ShareCommentary", "SharedUrl", "MediaUrl", "Visibility"],
                            ["2026-10-01 10:00:00", "https://www.linkedin.com/feed/update/urn%3Ali%3Aactivity%3A111",
                             "Primeira publicação #Dados #Python", "", "", "MEMBER_NETWORK"],
                            ["2026-10-08 10:00:00", "https://www.linkedin.com/feed/update/urn%3Ali%3Aactivity%3A222",
                             "Segunda publicação #Dados", "", "", "MEMBER_NETWORK"]]),
        "messages.csv": "conteúdo privado que não deve ser lido",
    }
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, text in files.items():
            archive.writestr(f"Basic_LinkedInDataExport/{name}", text.encode("utf-8-sig"))
    return buffer.getvalue()


def make_analytics_xlsx() -> bytes:
    from openpyxl import Workbook

    wb = Workbook()
    wb.active.title = "DISCOVERY"
    wb.active.append(["Overall Performance", "Impressions", 5000])
    top = wb.create_sheet("TOP POSTS")
    top.append(["Maximum of 50 posts available to include in this list"])
    top.append(["Post URL", "Post publish date", "Engagements", None, "Post URL", "Post publish date", "Impressions"])
    top.append(["https://www.linkedin.com/feed/update/urn:li:activity:111/", "10/01/2026", 40, None,
                "https://www.linkedin.com/feed/update/urn:li:activity:111/", "10/01/2026", 1200])
    top.append(["https://www.linkedin.com/feed/update/urn:li:activity:222/", "10/08/2026", 10, None,
                "https://www.linkedin.com/feed/update/urn:li:activity:222/", "10/08/2026", 400])
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


# --- Ficheiros exportados ---------------------------------------------------------------------------------

def test_parse_export_zip_reads_only_needed_fields():
    export = parse_export_zip(make_export_zip())
    assert export.profile.full_name == "Ana Teste"
    assert export.profile.headline == "Engenheira de dados"
    assert not hasattr(export.profile, "birth_date")  # dados sensíveis ignorados
    assert export.skills == ["Python", "SQL"]
    assert export.connections[0].full_name == "Rui Ligação"
    assert export.connections[0].connected_on == date(2024, 3, 5)
    assert not hasattr(export.connections[0], "email")
    assert [s.key for s in export.shares] == ["activity:111", "activity:222"]
    assert "messages.csv" not in export.files_found


@pytest.mark.parametrize("data", [b"", b"isto nao e um zip"])
def test_invalid_zip(data):
    with pytest.raises(LinkedInImportError):
        parse_export_zip(data)


def test_zip_without_expected_files():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("outro.txt", "x")
    with pytest.raises(LinkedInImportError, match="Não encontrei"):
        parse_export_zip(buffer.getvalue())


def test_zip_bomb_is_rejected(monkeypatch):
    from growth_agent.linkedin import export_import

    monkeypatch.setattr(export_import, "MAX_UNCOMPRESSED_BYTES", 100)
    with pytest.raises(LinkedInImportError, match="descomprimido"):
        parse_export_zip(make_export_zip())


def test_parse_analytics_xlsx_top_posts():
    analytics = parse_analytics_file(make_analytics_xlsx(), "estatisticas.xlsx")
    by_key = {p.key: p for p in analytics.posts}
    assert by_key["activity:111"].impressions == 1200 and by_key["activity:111"].engagements == 40
    assert by_key["activity:222"].impressions == 400
    assert "TOP POSTS" in analytics.sheets_found


def test_parse_analytics_template_csv():
    analytics = parse_analytics_file(analytics_template_csv(), "modelo.csv")
    assert analytics.posts[0].impressions == 1200 and analytics.posts[0].reactions == 35


def test_analytics_wrong_format():
    with pytest.raises(LinkedInImportError):
        parse_analytics_file(b"x", "ficheiro.pdf")


def test_helpers():
    assert post_key("https://www.linkedin.com/feed/update/urn%3Ali%3Ashare%3A999/") == "share:999"
    assert parse_date("05 Mar 2024") == date(2024, 3, 5)
    assert parse_date("lixo") is None


# --- Importação para a base de dados e análises -------------------------------------------------------------

def test_import_and_performance(services, profile):
    li = services.linkedin
    report = li.import_export(parse_export_zip(make_export_zip()))
    assert (report.connections_added, report.posts_added) == (1, 2)
    again = li.import_export(parse_export_zip(make_export_zip()))  # reimportar não duplica
    assert (again.connections_added, again.connections_updated) == (0, 1)
    metrics = li.import_analytics(parse_analytics_file(make_analytics_xlsx(), "e.xlsx"))
    assert metrics.posts_updated == 2 and metrics.posts_added == 0
    perf = li.performance()
    assert perf.metric == "impressions" and perf.best[0].value == 1200
    tags = {g.label: g for g in li.hashtag_stats()}
    assert tags["#Dados"].posts == 2  # #Python só aparece numa publicação: não entra (mínimo 2)
    assert "#Python" not in tags


def test_analytics_matched_by_date_when_urls_differ(services, profile):
    li = services.linkedin
    li.import_export(parse_export_zip(make_export_zip()))
    from growth_agent.linkedin.export_import import AnalyticsImport, PostMetrics

    li.import_analytics(AnalyticsImport(posts=[PostMetrics(
        url="https://www.linkedin.com/feed/update/urn:li:share:999/", published_on=date(2026, 10, 8), impressions=777)]))
    post = next(p for p in li.posts() if p.post_key == "activity:222")
    assert post.impressions == 777


def test_profile_prefill_from_export():
    from growth_agent.services.linkedin_data_service import LinkedInDataService

    data = LinkedInDataService.profile_prefill(parse_export_zip(make_export_zip()), "person")
    assert data["name"] == "Ana Teste" and data["headline"] == "Engenheira de dados"
    assert data["skills"] == ["Python", "SQL"] and data["profile_type"] == "person"
    assert "Analista — Empresa A (fictícia)" in data["competitive_advantages"]


def test_rank_contacts_and_convert_to_prospect(services, profile):
    li = services.linkedin
    li.import_export(parse_export_zip(make_export_zip()))
    ranked = li.rank_contacts(services.profile.get())
    assert ranked[0].contact.full_name == "Rui Ligação"
    assert any("cargo-alvo" in r for r in ranked[0].reasons)
    prospect_id = li.contact_to_prospect(ranked[0].contact.id)
    assert li.contact_to_prospect(ranked[0].contact.id) == prospect_id  # não cria duplicados
    prospect = services.prospects.get(prospect_id)
    assert prospect.contact_name == "Rui Ligação" and "1.º grau" in prospect.notes


def test_search_links_are_only_links(services, profile):
    links = services.linkedin.search_links(services.profile.get())
    assert links and all(url.startswith("https://www.linkedin.com/search/") for _, url in links)


def test_plan_in_demo_mode_and_drafts(services, profile, engine):
    plan = services.insights.generate_plan(engine, posts_per_week=2, weeks=2)
    assert len(plan.data.items) == 4
    scheduled = services.insights.schedule(plan.data, posts_per_week=2, start=date(2026, 11, 23))
    assert [s.planned_date.weekday() in (1, 2) for s in scheduled] == [True] * 4
    posts = services.insights.create_drafts(scheduled, provider="demo", model="x", prompt_version="plan-v1")
    assert all(p.status == PostStatus.DRAFT and p.planned_date for p in posts)


def test_plan_validation(services, profile, engine):
    from growth_agent.services.errors import ValidationFailed

    with pytest.raises(ValidationFailed):
        services.insights.generate_plan(engine, posts_per_week=0, weeks=1)


def test_performance_analysis_requires_data(services, profile, engine):
    from growth_agent.services.errors import ValidationFailed

    with pytest.raises(ValidationFailed, match="Importa primeiro"):
        services.insights.analyze_performance(engine)


def test_schedule_dates():
    dates = schedule_dates(3, [1, 3], date(2026, 11, 23))  # segunda-feira
    assert dates == [date(2026, 11, 24), date(2026, 11, 26), date(2026, 12, 1)]


# --- OAuth e publicação (HTTP simulado) ------------------------------------------------------------------------

class FakeResponse:
    def __init__(self, status: int, payload: dict | None = None, headers: dict | None = None) -> None:
        self.status_code = status
        self._payload = payload
        self.headers = headers or {}

    def json(self) -> dict:
        if self._payload is None:
            raise ValueError
        return self._payload


class FakeSession:
    def __init__(self, responses: list) -> None:
        self.responses = list(responses)
        self.calls: list[dict] = []

    def _next(self, **call):  # noqa: ANN003, ANN202
        self.calls.append(call)
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    def post(self, url, **kwargs):  # noqa: ANN001, ANN003, ANN201
        return self._next(method="POST", url=url, **kwargs)

    def get(self, url, **kwargs):  # noqa: ANN001, ANN003, ANN201
        return self._next(method="GET", url=url, **kwargs)

    def request(self, method, url, **kwargs):  # noqa: ANN001, ANN003, ANN201
        return self._next(method=method, url=url, **kwargs)


SETTINGS = LinkedInSettings(client_id="id-teste", client_secret="segredo-teste")


def test_settings_from_env(monkeypatch):
    monkeypatch.delenv("LINKEDIN_CLIENT_ID", raising=False)
    monkeypatch.delenv("LINKEDIN_CLIENT_SECRET", raising=False)
    assert not LinkedInSettings.from_env().configured
    monkeypatch.setenv("LINKEDIN_CLIENT_ID", "abc")
    monkeypatch.setenv("LINKEDIN_CLIENT_SECRET", "def")
    settings = LinkedInSettings.from_env()
    assert settings.configured and settings.can_publish


def test_settings_are_read_from_the_env_file_before_login(tmp_path, monkeypatch):
    # Erro encontrado ao configurar a app real: a página de entrada não lia o .env
    env = tmp_path / ".env"
    env.write_text("LINKEDIN_CLIENT_ID=id-do-ficheiro\nLINKEDIN_CLIENT_SECRET=segredo-do-ficheiro\n", encoding="utf-8")
    monkeypatch.setenv("GROWTH_AGENT_ENV_FILE", str(env))
    settings = LinkedInSettings.from_env()
    assert settings.configured and settings.client_id == "id-do-ficheiro"


def test_authorization_url_has_no_secret():
    url = LinkedInOAuth(SETTINGS).authorization_url("estado123")
    assert url.startswith("https://www.linkedin.com/oauth/v2/authorization?")
    assert "state=estado123" in url and "client_id=id-teste" in url
    assert "segredo" not in url
    assert "w_member_social" in url


def test_unconfigured_oauth():
    with pytest.raises(LinkedInAuthError):
        LinkedInOAuth(LinkedInSettings("", "")).authorization_url("x")


def test_token_exchange_and_userinfo():
    session = FakeSession([
        FakeResponse(200, {"access_token": "tok", "expires_in": 5184000, "scope": "openid,profile,email,w_member_social"}),
        FakeResponse(200, {"sub": "abc123", "name": "Ana Teste", "email": "ana@exemplo.pt", "email_verified": True}),
    ])
    oauth = LinkedInOAuth(SETTINGS, session)  # type: ignore[arg-type]
    token = oauth.exchange_code("codigo")
    assert token.has_scope("w_member_social") and not token.expired
    assert session.calls[0]["data"]["client_secret"] == "segredo-teste"  # segredo só no corpo do POST
    identity = oauth.userinfo(token)
    assert identity.sub == "abc123" and identity.email_verified


@pytest.mark.parametrize("response", [FakeResponse(400, {"error": "invalid"}), requests.ConnectionError()])
def test_token_exchange_errors(response):
    with pytest.raises(LinkedInAuthError):
        LinkedInOAuth(SETTINGS, FakeSession([response])).exchange_code("codigo")  # type: ignore[arg-type]


def test_callback_creates_account_and_validates_state(tmp_path):
    accounts = AccountService(tmp_path / "accounts.db")
    state = accounts.create_oauth_state("login")
    session = FakeSession([
        FakeResponse(200, {"access_token": "tok", "expires_in": 100, "scope": "openid profile email w_member_social"}),
        FakeResponse(200, {"sub": "abc123", "name": "Ana Teste", "email": "ana@exemplo.pt", "email_verified": True}),
    ])
    result = complete_callback(accounts, LinkedInOAuth(SETTINGS, session), code="c", state=state)  # type: ignore[arg-type]
    assert result.created and result.user.linkedin_sub == "abc123"
    with pytest.raises(AuthError):  # o mesmo state não pode ser reutilizado (CSRF/replay)
        complete_callback(accounts, LinkedInOAuth(SETTINGS, FakeSession([])), code="c", state=state)  # type: ignore[arg-type]
    accounts.db.dispose()


def test_callback_cancelled(tmp_path):
    accounts = AccountService(tmp_path / "accounts.db")
    state = accounts.create_oauth_state("login")
    with pytest.raises(LinkedInAuthError, match="cancelada"):
        complete_callback(accounts, LinkedInOAuth(SETTINGS, FakeSession([])), code="", state=state,  # type: ignore[arg-type]
                          error="user_cancelled_authorize")
    accounts.db.dispose()


def _token(scope: str = "openid w_member_social", expires: float = 3600) -> LinkedInToken:
    return LinkedInToken("tok", time.time() + expires, scope)


def test_publish_payload_follows_documentation():
    payload = build_payload("abc", "Olá", "PUBLIC")
    assert payload["author"] == "urn:li:person:abc"
    assert payload["specificContent"]["com.linkedin.ugc.ShareContent"]["shareMediaCategory"] == "NONE"
    assert payload["visibility"] == {"com.linkedin.ugc.MemberNetworkVisibility": "PUBLIC"}


def test_publish_success():
    session = FakeSession([FakeResponse(201, headers={"X-RestLi-Id": "urn:li:share:777"})])
    result = publish_text(_token(), "abc", "Texto aprovado", session=session)  # type: ignore[arg-type]
    assert result.url == "https://www.linkedin.com/feed/update/urn:li:share:777/"
    call = session.calls[0]
    assert call["url"] == "https://api.linkedin.com/v2/ugcPosts"
    assert call["headers"]["X-Restli-Protocol-Version"] == "2.0.0"


@pytest.mark.parametrize(("token", "text", "message"), [
    (_token(expires=-10), "x", "expirou"),
    (_token(scope="openid profile"), "x", "permissão"),
    (_token(), "   ", "vazio"),
    (_token(), "x" * 3001, "limite"),
])
def test_publish_is_refused_locally(token, text, message):
    with pytest.raises(LinkedInPublishError, match=message):
        publish_text(token, "abc", text, session=FakeSession([]))  # type: ignore[arg-type]


@pytest.mark.parametrize(("status", "message"), [(401, "já não é válida"), (403, "Share on LinkedIn"),
                                                 (429, "limite diário"), (500, "Nada foi publicado")])
def test_publish_http_errors(status, message):
    with pytest.raises(LinkedInPublishError, match=message):
        publish_text(_token(), "abc", "Texto", session=FakeSession([FakeResponse(status)]))  # type: ignore[arg-type]


def test_demo_seed_has_linkedin_data(tmp_path):
    from growth_agent.constants import Workspace
    from growth_agent.services.container import build_services
    from growth_agent.workspace import open_workspace

    sv = build_services(open_workspace(tmp_path, Workspace.DEMO))
    counts = sv.linkedin.counts()
    assert counts["posts_with_metrics"] == 10 and counts["contacts"] == 12
    assert len(sv.linkedin.weekday_stats()) >= 3  # publicações em dias diferentes
    assert all(p.url.startswith("https://www.linkedin.example/") for p in sv.linkedin.posts())
    assert date.today() - timedelta(days=80) < sv.linkedin.posts()[-1].published_on
