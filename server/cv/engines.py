"""Drawing-OCR engine registry with graceful fallback.

@module    server.cv.engines
@layer     ingest
@stability beta

``opencv-tesseract`` is always available (baseline); ``edocr2`` is an optional deep-learning engine;
``gemini-vision`` is an optional AI read of sheets. Heavy steps are opt-in and capped per call.
"""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional

import json, time, io, shutil
from .. import config
from . import edocr2_adapter as E2


def status(llm_key: bool = False) -> List[Dict[str, Any]]:
    """Describe each drawing-OCR engine and whether it is available here.

    Args:
        llm_key: True when a Gemini key is configured.

    Returns:
        One entry per engine (id, available, note).
    """
    tess = bool(shutil.which("tesseract"))
    try:
        import pytesseract

        has_py = True
    except Exception:
        has_py = False
    base = {
        "id": "opencv-tesseract",
        "name": "OpenCV + Tesseract (baseline)",
        "available": True,
        "why": (
            ""
            if (tess and has_py)
            else (
                "Tesseract binary not found – OCR of scanned pages disabled; layout / hidden-text / figure "
                "detection still run"
            )
        ),
    }
    return [
        base,
        E2.status(),
        {
            "id": "gemini-vision",
            "name": "AI vision (sheet classification)",
            "available": bool(llm_key),
            "why": "" if llm_key else "no API key configured on the server",
        },
    ]


def pick(preferred: str = "auto") -> Dict[str, Any]:
    """Choose the engine to use.

    Args:
        preferred: 'auto' or an engine id.

    Returns:
        Engine description (falls back to opencv-tesseract).
    """
    st = {s["id"]: s for s in status(True)}
    if preferred in ("edocr2",) and st["edocr2"]["available"]:
        return "edocr2"
    if preferred == "auto" and st["edocr2"]["available"]:
        return "edocr2"
    return "opencv-tesseract"


def _render(doc, n, max_side=2400):
    import pypdfium2 as pdfium, numpy as np, cv2

    from ..pdfium_lock import PDFIUM_LOCK

    with PDFIUM_LOCK:
        pdf = pdfium.PdfDocument(doc["path"])
        try:
            page = pdf[n - 1]
            w, h = page.get_size()
            sc = min(300 / 72, max_side / max(w, h))
            img = np.array(page.render(scale=sc).to_pil().convert("RGB"))
        finally:
            pdf.close()
    return cv2.cvtColor(img, cv2.COLOR_RGB2BGR)


def _tess(img):
    import pytesseract, cv2

    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    d = pytesseract.image_to_data(g, config="--psm 11", output_type=pytesseract.Output.DICT)
    words = [t.strip() for t, c in zip(d["text"], d["conf"]) if t.strip() and float(c) > 40]
    return {
        "other_text": words[:400],
        "dimensions_text": [w for w in words if any(ch.isdigit() for ch in w)][:300],
        "tables_text": [],
        "gdts_text": [],
    }


def drawing_pages(doc: Dict[str, Any], limit: int = 8) -> List[int]:
    """Pages of a document that look like drawing sheets (capped).

    Args:
        doc: Ingested document.
        limit: Maximum pages.

    Returns:
        1-based page numbers.
    """
    pr = [p["n"] for p in doc["pages"] if "drawing-sheet" in p["flags"] or p.get("drawing")]
    return (pr or [p["n"] for p in doc["pages"] if (p.get("visual") or {}).get("figures")])[:limit]


def ocr_document(
    doc: Dict[str, Any], engine: str = "auto", limit: int = 8, progress: Optional[Callable[..., None]] = None
) -> Dict[str, Any]:
    """Run the chosen engine over a document's drawing sheets; results are cached per (doc, engine, page).

    Args:
        doc: Ingested PDF.
        engine: Engine id or 'auto'.
        limit: Maximum sheets.
        progress: progress(stage, fraction, message).

    Returns:
        {engine, pages, errors}.
    """
    eng = pick(engine)
    out = {"engine": eng, "pages": {}, "errors": []}
    pages = drawing_pages(doc, limit)
    for i, n in enumerate(pages):
        if progress:
            progress("ocr", i / max(1, len(pages)), f"{eng}: sheet {n}")
        cache = config.STORE / "cache" / f"dwgocr_{doc['id']}_{eng}_{n}.json"
        if cache.exists():
            out["pages"][str(n)] = json.loads(cache.read_text())
            continue
        try:
            img = _render(doc, n)
            t = time.time()
            res = E2.run(img) if eng == "edocr2" else _tess(img)
            res["seconds"] = round(time.time() - t, 1)
            cache.write_text(json.dumps(res))
            out["pages"][str(n)] = res
        except Exception as e:
            out["errors"].append(f"p.{n}: {type(e).__name__}: {str(e)[:120]}")
            if eng == "edocr2":  # fall back for this sheet
                try:
                    out["pages"][str(n)] = dict(_tess(_render(doc, n)), engine_fallback="opencv-tesseract")
                except Exception:
                    pass
    return out


def ai_read_document(
    doc: Dict[str, Any], g: Any, limit: int = 6, progress: Optional[Callable[..., None]] = None
) -> Dict[int, List[Dict[str, Any]]]:
    """Optional vision read of drawing sheets with the server-side Gemini key.

    Args:
        doc: Ingested PDF.
        g: Gemini client.
        limit: Maximum sheets.
        progress: progress(stage, fraction, message).

    Returns:
        Items per page; empty without a key or on any failure.
    """
    from ..llm import gemini as G

    out = {}
    if not g or not g.enabled:
        return out
    for i, n in enumerate(drawing_pages(doc, limit)):
        if progress:
            progress("ai", i / max(1, limit), f"AI read: sheet {n}")
        try:
            import cv2

            img = _render(doc, n, max_side=1800)
            ok, buf = cv2.imencode(".png", img)
            items = G.llm_read_drawing(g, buf.tobytes()) if ok else []
            if items:
                out[str(n)] = items
        except G.LLMUnavailable:
            break
        except Exception:
            continue
    return out


def inject_ai(doc: Dict[str, Any], items_by_page: Dict[int, List[Dict[str, Any]]]) -> None:
    """Add AI-read annotations to an in-memory document as lines prefixed [AI-read]; never persisted into
    the ingest cache.

    Args:
        doc: Ingested document (modified in place).
        items_by_page: Output of ai_read_document.

    Returns:
        None
    """
    for n, items in (items_by_page or {}).items():
        p = doc["pages"][int(n) - 1] if int(n) <= len(doc["pages"]) else None
        if not p:
            continue
        for it in items:
            t = "[AI-read] " + it["text"]
            k = len(p["lines"])
            p["lines"].append(
                {"t": t, "cells": [t], "b": [0, 5 + k, 0, 15 + k], "sz": 8, "bold": False, "cx": [0]}
            )
        p["text"] = (p.get("text") or "") + "\n" + "\n".join("[AI-read] " + it["text"] for it in items)
