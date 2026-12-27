"""Ergänzt freigegebene Bilder in vorhandenen Maskenabschnitten."""
import json
import re
import shutil
import sys
from pathlib import Path

from PIL import Image

from handbuch_screenshot_slug import route_to_img_slug


def valid_webp(path: Path) -> bool:
    if path.is_symlink() or not path.is_file():
        return False
    try:
        with Image.open(path, formats=["WEBP"]) as image:
            if image.is_animated:
                return False
            image.load()
            return True
    except (OSError, ValueError, Image.DecompressionBombError):
        return False


def supplement(root: Path, batches: Path) -> int:
    target = root / "screenshot-manifest.json"
    data = json.loads(target.read_text(encoding="utf-8"))
    entries = {item["slug"]: item for item in data["entries"]}
    images = root / "img"
    images.mkdir(exist_ok=True)
    changed = False
    seen = set()
    for manifest in sorted(batches.glob("*/screenshot-manifest.json")):
        for item in json.loads(manifest.read_text(encoding="utf-8"))["entries"]:
            if item.get("approval") != "approved" or item.get("status") != "ok":
                continue
            slug = item["slug"]
            if not re.fullmatch("[a-z0-9_-]+", slug) or slug != route_to_img_slug(item["path"]):
                raise ValueError("Bild und Route passen nicht zusammen")
            if slug in seen:
                raise ValueError("Doppelte Bildkennung")
            seen.add(slug)
            dest = images / (slug + ".webp")
            if dest.exists() or dest.is_symlink():
                continue
            if slug in entries and entries[slug]["path"] != item["path"]:
                raise ValueError("Abweichende Bestandsroute")
            source = manifest.parent / "img" / dest.name
            if source.is_symlink() or not item.get("imageQc", {}).get("ok"):
                raise ValueError("Bildprüfung fehlt")
            if not valid_webp(source):
                raise ValueError("Ungültiges WebP")
            shutil.copyfile(source, dest)
            entries[slug] = item
            changed = True
    if changed:
        data["entries"] = sorted(entries.values(), key=lambda e: e["path"])
        target.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    added = 0
    for chapter in root.glob("*.md"):
        original = chapter.read_bytes().decode("utf-8")
        parts = re.split(r"(?m)(?=^#{1,3} )", original)
        for index, section in enumerate(parts):
            if not section.startswith("### ") or re.search(r"!\[|<img\b|<picture\b", section, re.I):
                continue
            routes = re.findall(r"(?m)^\*\*Route:\*\* (?:`/([^`]+)`|Startseite) · \*\*Modul:\*\*", section)
            if len(routes) != 1 or section.count("**Schritte:**") != 1:
                continue
            slug = route_to_img_slug(routes[0])
            entry = entries.get(slug, {})
            if entry.get("approval") != "approved" or entry.get("status") != "ok" or entry.get("path") != routes[0]:
                continue
            image = images / (slug + ".webp")
            if entry.get("imageQc", {}).get("ok") is False or not valid_webp(image):
                continue
            title = section.splitlines()[0][4:].replace("[", "(").replace("]", ")")
            newline = "\r\n" if "\r\n" in section else "\n"
            shot = f"![{title} — Bedienoberfläche](img/{slug}.webp)"
            parts[index] = section.replace("**Schritte:**", shot + newline * 2 + "**Schritte:**", 1)
            added += 1
        updated = "".join(parts)
        if updated != original:
            chapter.write_bytes(updated.encode("utf-8"))
    return added


if __name__ == "__main__":
    print(supplement(Path("docs/benutzerhandbuch"), Path(sys.argv[1])), "Abbildungen ergänzt")
