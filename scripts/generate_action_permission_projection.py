"""Rollen-Projektion der Maskenaktionen aus den Abhaengigkeiten ihrer Kommandowege (STAMMDATEN-BEARBEITEN-20261019).

Die Oberflaeche gab eine Aktion bisher nur frei, wenn ihr ``permission``-Name als Scope im Token stand (``erp_scopes``
je Nutzer) — ein Fachanwender mit der passenden Bereichsrolle sah den Knopf nicht, obwohl der Server ihn zuliess.
Hier entsteht dieselbe Entscheidung wie auf dem Server: Fuer jede Aktion mit Kommandoweg (und die Anlage) werden die Rollen der
``require_roles``-Abhaengigkeiten dieses Wegs gelesen. Jede Gruppe muss erfuellt sein (eine Rolle daraus).

    python scripts/generate_action_permission_projection.py          # schreiben
    python scripts/generate_action_permission_projection.py --check  # Drift pruefen

Wie ``generate_beleg_permission_projection.py``: eine Quelle (der Server), die Maske projiziert nur.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
OUT = ROOT / "packages/frontend-web/src/components/mask-builder/runtime/action-permissions.generated.json"


def _rollen_gruppen(dependant) -> list[list[str]]:  # noqa: ANN001
    gruppen: list[list[str]] = []
    stack = list(dependant.dependencies)
    while stack:
        dep = stack.pop()
        call = dep.call
        if getattr(call, "__qualname__", "").startswith("require_roles.<locals>"):
            frei = dict(zip(call.__code__.co_freevars, (c.cell_contents for c in call.__closure__ or ())))
            rollen = sorted(set(frei.get("needed") or ()) - {"manager"})
            if rollen and rollen not in gruppen:
                gruppen.append(rollen)
        stack.extend(dep.dependencies)
    return sorted(gruppen)


def _route(app, pfad: str, methode: str):  # noqa: ANN001
    """Leaf-APIRoute mit ``dependant`` finden (FastAPI ≥0.165: ``matches`` trifft oft nur den Include-Router)."""
    from fastapi.routing import APIRoute

    konkret = re.sub(r"\{[^}]+\}", "X", pfad)
    methode_u = methode.upper()

    def _walk(routes, prefix: str = ""):  # noqa: ANN001
        for route in routes:
            if isinstance(route, APIRoute) and hasattr(route, "dependant"):
                full = prefix + route.path
                if methode_u in (route.methods or set()) and re.sub(r"\{[^}]+\}", "X", full) == konkret:
                    return route
                continue
            nested = getattr(route, "routes", None)
            if nested:
                found = _walk(nested, prefix + (getattr(route, "path", None) or ""))
                if found is not None:
                    return found
            orig = getattr(route, "original_router", None)
            if orig is not None and hasattr(orig, "routes"):
                ctx = getattr(route, "include_context", None)
                found = _walk(orig.routes, prefix + (getattr(ctx, "prefix", "") if ctx else ""))
                if found is not None:
                    return found
            app_obj = getattr(route, "app", None)
            if app_obj is not None and hasattr(app_obj, "routes"):
                found = _walk(app_obj.routes, prefix + (getattr(route, "path", None) or ""))
                if found is not None:
                    return found
        return None

    return _walk(app.router.routes)


def render() -> str:
    from app.core.screen_definitions import _SCREEN_DEFINITIONS, get_screen_definition
    from main import app
    from app.core.stamm_object_page_parent import ensure_stamm_screen_registry
    ensure_stamm_screen_registry()

    screens: dict[str, dict[str, list[list[str]]]] = {}
    for screen_id in sorted(_SCREEN_DEFINITIONS):
        definition = get_screen_definition(screen_id) or {}
        anlage = definition.get("creation") or {}
        anlage_als_aktion = [{"permission": anlage.get("permission"), "commandEndpoint": anlage.get("endpoint"),
                              "method": "POST"}] if anlage.get("endpoint") else []
        tabellen = [*(definition.get("tables") or []),
                    *(t for tab in definition.get("tabs") or [] for t in tab.get("tables") or [])]
        zeilen = [aktion for tabelle in tabellen for aktion in tabelle.get("rowActions") or []]
        formularrechte: dict[str, list[list[str]]] = {}
        for action in [*(definition.get("actions") or []), *zeilen, *anlage_als_aktion]:
            permission = action.get("permission")
            download = action.get("download") or {}
            flow = action.get("inputFlow") or {}
            endpoint = download.get("endpoint") or action.get("commandEndpoint")
            formular = not endpoint and flow.get("kind") == "humanForm" and flow.get("projectPermission") is True
            if formular:
                endpoint = flow.get("submitEndpoint")
            if not permission or not endpoint or permission.startswith(("belege.", "platform:")):
                continue
            method = flow.get("method") if formular else action.get("method")
            route = _route(app, endpoint, "GET" if download else str(method or "POST").upper())
            gruppen = _rollen_gruppen(route.dependant) if route is not None and hasattr(route, "dependant") else []
            if formular:
                if not gruppen:
                    raise ValueError(f"{screen_id}: keine Rollen fuer {method} {endpoint}")
                bekannte = formularrechte.setdefault(permission, [])
                bekannte.extend(gruppe for gruppe in gruppen if gruppe not in bekannte)
            elif gruppen:
                screens.setdefault(screen_id, {})[permission] = gruppen
        for permission, gruppen in formularrechte.items():
            screens.setdefault(screen_id, {}).setdefault(permission, gruppen)
    from app.services.studio_entity_contracts import EntitySpec, POLICIES
    from app.services.studio_entity_router import build_router
    generated_entities = {}
    for domain in POLICIES:
        spec = EntitySpec(name='studio_permission_probe', domain=domain, label='Permission projection',
                          columns=[{'name':'label','type':'text','nullable':False}])
        commands = build_router(spec)
        route = next(route for route in commands.routes if route.path.endswith('/actions/create'))
        generated_entities[f'studio.entity.{domain}.write'] = _rollen_gruppen(route.dependant)
    return json.dumps({"schemaVersion": 1, "source": "require_roles der Kommandowege (scripts/"
                       "generate_action_permission_projection.py)", "screens": screens, "generatedEntities": generated_entities},
                      ensure_ascii=False, indent=2) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    expected = render()
    if args.check:
        if not OUT.exists() or OUT.read_text(encoding="utf-8") != expected:
            print("Projektion der Aktionsrechte veraltet; neu erzeugen.")
            return 1
        print("Projektion der Aktionsrechte aktuell.")
        return 0
    OUT.write_text(expected, encoding="utf-8", newline="\n")
    print(f"Geschrieben: {OUT.relative_to(ROOT)} ({sum(len(v) for v in json.loads(expected)['screens'].values())} "
          "Aktionsrechte)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
