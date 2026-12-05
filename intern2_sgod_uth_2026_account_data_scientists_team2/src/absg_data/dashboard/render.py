"""Render a dashboard view model as one self-contained HTML page (no network, no script)."""

from __future__ import annotations

from jinja2 import Environment, PackageLoader, StrictUndefined, select_autoescape

from absg_data.dashboard.views import Dashboard


def render_html(dashboard: Dashboard, generated_at: str) -> str:
    environment = Environment(
        loader=PackageLoader("absg_data.dashboard", "templates"),
        autoescape=select_autoescape(["html", "j2"]),
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    template = environment.get_template("dashboard.html.j2")
    return template.render(dashboard=dashboard, generated_at=generated_at)
