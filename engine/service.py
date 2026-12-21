"""Public synchronous interface for backend workers. No GUI or model client."""
import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from engine.catalog import FONTS_DIR, OUTPUT_DIR, ROOT
from engine.integrated_generation import generate_integrated
from engine.preview import create_preview
from engine.workflow import normalize_spec


@dataclass(frozen=True)
class Result:
    version: str
    ttf: Path
    preview: Path | None
    quality: Path
    geometry: Path


@lru_cache(maxsize=1)
def _catalog(stamp, size):
    entries = json.loads((ROOT / "font_catalog.json").read_text(encoding="utf-8"))
    return {entry["id"]: entry for entry in entries if entry["can_generate"]}


def _available():
    stat = (ROOT / "font_catalog.json").stat()
    return _catalog(stat.st_mtime_ns, stat.st_size)


def list_fonts():
    """Only public fields. Catalog ids are relative to fonts/base."""
    keys = ("id", "family", "style", "latin", "cyrillic", "weight_class")
    return [{key: entry.get(key) for key in keys}
            for entry in _available().values() if (FONTS_DIR / entry["id"]).is_file()]


def render(payload: dict, *, output_root: Path = OUTPUT_DIR, preview: bool = True) -> Result:
    """Validate a JSON object and export one full font. The caller owns storage."""
    if not isinstance(payload, dict) or not isinstance(payload.get("base_font"), str):
        raise ValueError("Ожидается объект со строковым полем base_font")
    if payload["base_font"] not in _available():
        raise ValueError("Шрифт не входит в доступный каталог")
    spec = normalize_spec(payload)
    path = generate_integrated(spec, Path(output_root))
    image = create_preview(path) if preview else None
    return Result(version=path.parent.name, ttf=path, preview=image,
                  quality=path.with_name("quality_report.json"),
                  geometry=path.with_name("advanced_report.json"))
