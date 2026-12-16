"""Dados importados do LinkedIn: publicações, estatísticas, hashtags e rede de ligações.

Todas as métricas aqui são calculadas de forma determinística a partir dos ficheiros importados pelo
utilizador. A IA só é usada depois, noutro serviço, para interpretar estes números.
"""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from typing import Any
from urllib.parse import quote_plus

from sqlalchemy import delete, func, select

from growth_agent.db import Database
from growth_agent.db.models import CompanyProfile, LinkedInPost, NetworkContact
from growth_agent.linkedin.export_import import AnalyticsImport, LinkedInExport, post_key
from growth_agent.services import scoring
from growth_agent.services.errors import NotFound
from growth_agent.services.prospect_service import ProspectService
from growth_agent.utils.dates import WEEKDAYS_PT, format_date
from growth_agent.utils.text import keyword_map, split_list, strip_accents

_HASHTAG_RE = re.compile(r"(?<!\w)#(\w{2,60})", re.UNICODE)
MIN_POSTS_PER_HASHTAG = 2


@dataclass
class ImportReport:
    connections_added: int = 0
    connections_updated: int = 0
    posts_added: int = 0
    posts_updated: int = 0
    warnings: list[str] = field(default_factory=list)


@dataclass
class PostStat:
    id: int
    url: str
    published_on: date | None
    text: str
    impressions: int | None
    engagements: int | None
    value: float
    engagement_rate: float | None


@dataclass
class PerformanceSummary:
    metric: str  # "impressions" ou "engagements"
    metric_label: str
    posts_total: int
    posts_with_metric: int
    posts_with_text: int
    average: float
    best: list[PostStat]
    worst: list[PostStat]


@dataclass
class GroupStat:
    label: str
    posts: int
    average: float
    vs_overall_pct: float


@dataclass
class ContactMatch:
    contact: NetworkContact
    score: int
    reasons: list[str]


def hashtags_in(text: str) -> list[str]:
    seen: dict[str, str] = {}
    for tag in _HASHTAG_RE.findall(text or ""):
        seen.setdefault(strip_accents(tag).lower(), f"#{tag}")
    return list(seen.values())


def _camel(text: str) -> str:
    return "".join(word[:1].upper() + word[1:] for word in re.findall(r"\w+", text))


class LinkedInDataService:
    def __init__(self, db: Database, prospects: ProspectService) -> None:
        self.db = db
        self.prospects = prospects

    # --- Importação --------------------------------------------------------------------------------

    def import_export(self, export: LinkedInExport) -> ImportReport:
        report = ImportReport(warnings=list(export.warnings))
        with self.db.session() as s:
            existing = {(c.profile_url or f"{c.full_name}|{c.company}").lower(): c
                        for c in s.scalars(select(NetworkContact))}
            for conn in export.connections:
                key = (conn.url or f"{conn.full_name}|{conn.company}").lower()
                row = existing.get(key)
                if row is None:
                    row = NetworkContact(full_name=conn.full_name, company=conn.company, position=conn.position,
                                         profile_url=conn.url, connected_on=conn.connected_on)
                    s.add(row)
                    existing[key] = row
                    report.connections_added += 1
                else:
                    row.company, row.position = conn.company, conn.position
                    row.connected_on = row.connected_on or conn.connected_on
                    report.connections_updated += 1
            posts = {p.post_key: p for p in s.scalars(select(LinkedInPost)) if p.post_key}
            for share in export.shares:
                key = share.key or f"sem-url:{share.published_on}:{hash(share.text) & 0xFFFF}"
                row = posts.get(key)
                if row is None:
                    row = LinkedInPost(post_key=key, url=share.url, published_on=share.published_on,
                                       text=share.text, source="linkedin_export")
                    s.add(row)
                    posts[key] = row
                    report.posts_added += 1
                else:
                    row.text = row.text or share.text
                    row.published_on = row.published_on or share.published_on
                    report.posts_updated += 1
        return report

    def import_analytics(self, analytics: AnalyticsImport) -> ImportReport:
        """Junta as estatísticas às publicações: pelo identificador do URL ou, em último caso, pela data."""
        report = ImportReport(warnings=list(analytics.warnings))
        with self.db.session() as s:
            posts = list(s.scalars(select(LinkedInPost)))
            by_key = {p.post_key: p for p in posts if p.post_key}
            by_date: dict[date, list[LinkedInPost]] = defaultdict(list)
            for p in posts:
                if p.published_on:
                    by_date[p.published_on].append(p)
            unmatched = 0
            for metrics in analytics.posts:
                row = by_key.get(metrics.key)
                if row is None and metrics.published_on:
                    candidates = [p for p in by_date.get(metrics.published_on, []) if p.impressions is None
                                  and p.engagements is None]
                    if len(candidates) == 1:
                        row = candidates[0]
                if row is None:
                    unmatched += 1
                    row = LinkedInPost(post_key=metrics.key, url=metrics.url, published_on=metrics.published_on,
                                       text=metrics.text, source="linkedin_analytics")
                    s.add(row)
                    by_key[metrics.key] = row
                    report.posts_added += 1
                else:
                    report.posts_updated += 1
                for attr in ("impressions", "engagements", "reactions", "comments", "shares"):
                    value = getattr(metrics, attr)
                    if value is not None:
                        setattr(row, attr, value)
                if metrics.text and not row.text:
                    row.text = metrics.text
            if unmatched:
                report.warnings.append(
                    f"{unmatched} publicação(ões) das estatísticas não foram associadas a um texto importado. Ficam "
                    "guardadas só com as métricas; importa o arquivo de dados (Shares.csv) para obteres o texto."
                )
        return report

    @staticmethod
    def profile_prefill(export: LinkedInExport, profile_type: str) -> dict[str, Any]:
        """Campos do perfil pré-preenchidos a partir do arquivo — o utilizador revê e completa antes de guardar."""
        p = export.profile
        positions = export.positions[:4]
        experience = "; ".join(f"{x.title} — {x.company}".strip(" —") for x in positions if x.title or x.company)
        data: dict[str, Any] = {"profile_type": profile_type, "skills": export.skills[:30]}
        if p is not None:
            data.update({
                "name": p.full_name, "headline": p.headline, "sector": p.industry,
                "description": p.summary, "geographic_market": p.location,
            })
        if experience:
            data["competitive_advantages"] = experience
        if export.skills:
            data["products_services"] = "; ".join(export.skills[:12])
        return {k: v for k, v in data.items() if v}

    def record_app_post(self, *, url: str, text: str, published_on: date) -> LinkedInPost:
        """Regista uma publicação feita através da aplicação. As estatísticas chegam depois pela exportação
        oficial (associadas pelo URL ou, se for única nesse dia, pela data)."""
        key = post_key(url) if url else ""
        with self.db.session() as s:
            row = s.scalars(select(LinkedInPost).where(LinkedInPost.post_key == key)).first() if key else None
            if row is None:
                row = LinkedInPost(post_key=key, url=url, published_on=published_on, text=text, source="app")
                s.add(row)
            else:
                row.text = row.text or text
            s.flush()
            return row

    def counts(self) -> dict[str, int]:
        with self.db.session() as s:
            return {
                "contacts": int(s.scalar(select(func.count(NetworkContact.id))) or 0),
                "posts": int(s.scalar(select(func.count(LinkedInPost.id))) or 0),
                "posts_with_metrics": int(s.scalar(select(func.count(LinkedInPost.id)).where(
                    (LinkedInPost.impressions.is_not(None)) | (LinkedInPost.engagements.is_not(None)))) or 0),
                "app_posts": int(s.scalar(select(func.count(LinkedInPost.id)).where(
                    LinkedInPost.source == "app")) or 0),
            }

    def delete_imported(self) -> None:
        with self.db.session() as s:
            s.execute(delete(NetworkContact))
            s.execute(delete(LinkedInPost))

    # --- Desempenho das publicações -------------------------------------------------------------------

    def posts(self) -> list[LinkedInPost]:
        with self.db.session() as s:
            return list(s.scalars(select(LinkedInPost).order_by(LinkedInPost.published_on.desc().nulls_last())))

    def _stats(self) -> tuple[str, list[PostStat]]:
        posts = self.posts()
        with_impressions = [p for p in posts if p.impressions is not None]
        metric = "impressions" if with_impressions else "engagements"
        stats: list[PostStat] = []
        for p in posts:
            value = p.impressions if metric == "impressions" else p.engagements
            if value is None:
                continue
            rate = round(100 * p.engagements / p.impressions, 2) if p.engagements is not None and p.impressions else None
            stats.append(PostStat(p.id, p.url, p.published_on, p.text, p.impressions, p.engagements, float(value), rate))
        return metric, stats

    def performance(self, top: int = 5) -> PerformanceSummary | None:
        metric, stats = self._stats()
        if not stats:
            return None
        ordered = sorted(stats, key=lambda x: x.value, reverse=True)
        return PerformanceSummary(
            metric=metric,
            metric_label="impressões" if metric == "impressions" else "interações",
            posts_total=len(self.posts()),
            posts_with_metric=len(stats),
            posts_with_text=sum(1 for s in stats if s.text),
            average=round(sum(s.value for s in stats) / len(stats), 1),
            best=ordered[:top],
            worst=list(reversed(ordered[-top:])) if len(ordered) > top else [],
        )

    @staticmethod
    def _grouped(groups: dict[str, list[float]], overall: float, min_posts: int) -> list[GroupStat]:
        result = []
        for label, values in groups.items():
            if len(values) < min_posts:
                continue
            avg = sum(values) / len(values)
            result.append(GroupStat(label, len(values), round(avg, 1),
                                    round(100 * (avg - overall) / overall, 1) if overall else 0.0))
        return sorted(result, key=lambda g: g.average, reverse=True)

    def hashtag_stats(self, min_posts: int = MIN_POSTS_PER_HASHTAG) -> list[GroupStat]:
        _, stats = self._stats()
        stats = [s for s in stats if s.text]
        if not stats:
            return []
        overall = sum(s.value for s in stats) / len(stats)
        groups: dict[str, list[float]] = defaultdict(list)
        for s in stats:
            for tag in hashtags_in(s.text):
                groups[tag].append(s.value)
        return self._grouped(groups, overall, min_posts)

    def weekday_stats(self) -> list[GroupStat]:
        _, stats = self._stats()
        stats = [s for s in stats if s.published_on]
        if not stats:
            return []
        overall = sum(s.value for s in stats) / len(stats)
        groups: dict[str, list[float]] = defaultdict(list)
        for s in stats:
            groups[WEEKDAYS_PT[s.published_on.weekday()]].append(s.value)
        return self._grouped(groups, overall, 1)

    def length_stats(self) -> list[GroupStat]:
        _, stats = self._stats()
        stats = [s for s in stats if s.text]
        if not stats:
            return []
        overall = sum(s.value for s in stats) / len(stats)
        groups: dict[str, list[float]] = defaultdict(list)
        for s in stats:
            size = len(s.text)
            label = "Curta (< 700)" if size < 700 else "Média (700–1500)" if size <= 1500 else "Longa (> 1500)"
            groups[label].append(s.value)
        return self._grouped(groups, overall, 1)

    def best_weekdays(self, n: int = 3, min_posts: int = 2) -> list[int]:
        """Índices (0 = segunda) dos melhores dias. Só conta dias com pelo menos ``min_posts`` publicações;
        os restantes lugares são preenchidos com terça, quarta e quinta (valores por defeito, não estatísticos)."""
        reliable = [WEEKDAYS_PT.index(g.label) for g in self.weekday_stats() if g.posts >= min_posts]
        defaults = [d for d in (1, 2, 3, 0, 4) if d not in reliable]
        return (reliable + defaults)[:n]

    def has_reliable_weekdays(self, min_posts: int = 2) -> bool:
        return any(g.posts >= min_posts for g in self.weekday_stats())

    def suggested_hashtags(self, profile: CompanyProfile | None, n: int = 8) -> list[tuple[str, str]]:
        """Hashtags sugeridas com o motivo: as que tiveram desempenho acima da média e as do perfil."""
        suggestions: list[tuple[str, str]] = []
        seen: set[str] = set()
        for g in self.hashtag_stats():
            if g.vs_overall_pct > 0 and g.label.lower() not in seen:
                suggestions.append((g.label, f"{g.posts} publicações, {g.vs_overall_pct:+.0f}% face à média"))
                seen.add(g.label.lower())
        if profile is not None:
            terms = list(profile.skills or [])[:6] + [profile.sector] + split_list(profile.products_services)[:3]
            for term in terms:
                tag = f"#{_camel(term)}" if term else ""
                if tag and len(tag) <= 40 and tag.lower() not in seen:
                    suggestions.append((tag, "relacionada com o teu perfil (sem dados de desempenho)"))
                    seen.add(tag.lower())
        return suggestions[:n]

    def analysis_context(self) -> dict[str, Any]:
        """Resumo numérico enviado à IA (e usado pela resposta predefinida)."""
        perf = self.performance()
        if perf is None:
            return {}

        def excerpt(s: PostStat) -> dict[str, Any]:
            return {"date": format_date(s.published_on), "value": int(s.value),
                    "rate": s.engagement_rate, "text": (s.text or "(sem texto importado)")[:400],
                    "hashtags": hashtags_in(s.text)}

        return {
            "metric_label": perf.metric_label,
            "posts_with_metric": perf.posts_with_metric,
            "average": perf.average,
            "best": [excerpt(s) for s in perf.best],
            "worst": [excerpt(s) for s in perf.worst],
            "hashtags": [{"tag": g.label, "posts": g.posts, "avg": g.average, "vs": g.vs_overall_pct}
                         for g in self.hashtag_stats()[:10]],
            "weekdays": [{"day": g.label, "posts": g.posts, "avg": g.average, "vs": g.vs_overall_pct}
                         for g in self.weekday_stats()],
            "lengths": [{"length": g.label, "posts": g.posts, "avg": g.average, "vs": g.vs_overall_pct}
                        for g in self.length_stats()],
        }

    # --- Rede (ligações de 1.º grau importadas) ---------------------------------------------------------

    def contacts(self, search: str = "") -> list[NetworkContact]:
        with self.db.session() as s:
            stmt = select(NetworkContact)
            if search.strip():
                like = f"%{search.strip()}%"
                stmt = stmt.where(NetworkContact.full_name.ilike(like) | NetworkContact.company.ilike(like)
                                  | NetworkContact.position.ilike(like))
            return list(s.scalars(stmt.order_by(NetworkContact.full_name)))

    def rank_contacts(self, profile: CompanyProfile, *, focus: str = "", limit: int = 30) -> list[ContactMatch]:
        """Ordena as ligações por relevância para os objetivos do perfil (regras explícitas, sem IA).

        Cargo (até 45): cargo-alvo do perfil (45) ou cargo de direção (20).
        Interesse (até 35): termos em comum com setores de interesse, área, competências ou o foco indicado.
        Objetivos (até 20): termos em comum com os objetivos e o público do perfil.
        """
        interest = keyword_map(" ".join([*profile.target_sectors, profile.sector, *(profile.skills or []), focus]))
        goals = keyword_map(f"{profile.commercial_goals} {profile.target_audience}")
        matches: list[ContactMatch] = []
        for contact in self.contacts():
            text = f"{contact.position} {contact.company}"
            reasons: list[str] = []
            score = 0
            if contact.position and profile.target_roles:
                factor, _ = scoring.role_match(contact.position, list(profile.target_roles))
                if factor == 1:
                    score += 45
                    reasons.append(f"cargo-alvo («{contact.position}»)")
                elif factor > 0:
                    score += 20
                    reasons.append("cargo de direção")
            words = keyword_map(text)
            shared_interest = [words[k] for k in words if k in interest]
            if shared_interest:
                score += 35 if len(shared_interest) >= 2 else 20
                reasons.append("interesse em comum: " + ", ".join(shared_interest[:3]))
            shared_goals = [words[k] for k in words if k in goals and words[k] not in shared_interest]
            if shared_goals:
                score += 20
                reasons.append("ligado aos teus objetivos: " + ", ".join(shared_goals[:3]))
            if score:
                matches.append(ContactMatch(contact, min(score, 100), reasons))
        matches.sort(key=lambda m: (-m.score, m.contact.full_name))
        return matches[:limit]

    def contact_to_prospect(self, contact_id: int) -> int:
        """Cria (ou reutiliza) um potencial cliente a partir de uma ligação, para usar mensagens e CRM."""
        with self.db.session() as s:
            contact = s.get(NetworkContact, contact_id)
            if contact is None:
                raise NotFound("A ligação já não existe.")
            if contact.prospect_id:
                return contact.prospect_id
            snapshot = (contact.full_name, contact.company, contact.position, contact.connected_on)
        name, company, position, connected_on = snapshot
        since = f" desde {format_date(connected_on)}" if connected_on else ""
        prospect = self.prospects.create({
            "company_name": (company or name)[:150], "contact_name": name[:120], "contact_role": position[:120],
            "notes": f"Ligação de 1.º grau no LinkedIn{since} (importada do arquivo oficial).",
        }, source="linkedin_rede")
        with self.db.session() as s:
            row = s.get(NetworkContact, contact_id)
            if row is not None:
                row.prospect_id = prospect.id
        return prospect.id

    @staticmethod
    def search_links(profile: CompanyProfile) -> list[tuple[str, str]]:
        """Pesquisas para o utilizador abrir no LinkedIn (a aplicação não pesquisa nem recolhe resultados)."""
        region = (profile.target_regions or [profile.geographic_market or "Portugal"])[0].replace(
            "Portugal (todo o país)", "Portugal")
        links: list[tuple[str, str]] = []
        for role in list(profile.target_roles or [])[:3]:
            sector = (profile.target_sectors or [""])[0]
            query = f"{role} {sector}".strip()
            links.append((f"Pessoas: {query}",
                          f"https://www.linkedin.com/search/results/people/?keywords={quote_plus(query)}"))
        if profile.profile_type == "person":
            job = profile.headline or profile.sector
            if job:
                links.append((f"Ofertas de emprego: {job} ({region})",
                              f"https://www.linkedin.com/jobs/search/?keywords={quote_plus(job)}"
                              f"&location={quote_plus(region)}"))
        return links
