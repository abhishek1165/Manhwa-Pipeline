"""
Stage 1 — Extract
Input:  a PDF file path OR a URL
Output: projects/<name>/01_raw_text/raw_text.json

For PDFs: pulls real text per page via PyMuPDF. Pages with little/no
extractable text (scanned images) are rasterized and sent to Gemini's vision
input as an OCR fallback — no separate Tesseract install needed.

For URLs: fetches the page and pulls the main article/chapter text with
trafilatura, stripping nav/ads/boilerplate.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config
from utils.io_helpers import project_paths, save_json, update_manifest
from utils.llm_client import call_llm_vision_text

OCR_THRESHOLD_CHARS = 20  # pages with less real text than this are treated as scanned


def extract_from_pdf(pdf_path, tmp_dir):
    import fitz  # PyMuPDF

    doc = fitz.open(pdf_path)
    pages = []
    for i, page in enumerate(doc):
        text = page.get_text("text").strip()
        method = "text"
        if len(text) < OCR_THRESHOLD_CHARS:
            # Likely a scanned page — rasterize and OCR via vision.
            pix = page.get_pixmap(dpi=200)
            img_path = os.path.join(tmp_dir, f"page_{i:03d}.png")
            pix.save(img_path)
            text = call_llm_vision_text(
                img_path,
                "Transcribe all readable text on this page image verbatim, "
                "preserving paragraph breaks. Return only the transcribed "
                "text, no commentary.",
            ).strip()
            method = "ocr"
        pages.append({"page_number": i + 1, "text": text, "extraction_method": method})
    doc.close()
    full_text = "\n\n".join(p["text"] for p in pages)
    return pages, full_text


def extract_from_url(url):
    import requests
    import trafilatura

    resp = requests.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0"})
    resp.raise_for_status()
    extracted = trafilatura.extract(resp.text, include_comments=False, include_tables=False)
    if not extracted:
        raise RuntimeError(
            "trafilatura could not find article content at this URL — "
            "the page may be paywalled, JS-rendered, or not article-shaped."
        )
    return extracted


def run(source, project_name):
    paths = project_paths(project_name)
    is_url = source.startswith("http://") or source.startswith("https://")

    if is_url:
        full_text = extract_from_url(source)
        pages = [{"page_number": 1, "text": full_text, "extraction_method": "url"}]
    else:
        if not os.path.exists(source):
            raise FileNotFoundError(f"Input file not found: {source}")
        pages, full_text = extract_from_pdf(source, paths["raw_text"])

    data = {
        "source": source,
        "source_type": "url" if is_url else "pdf",
        "pages": pages,
        "full_text": full_text,
        "word_count": len(full_text.split()),
    }
    out_path = save_json(os.path.join(paths["raw_text"], "raw_text.json"), data)
    update_manifest(paths["root"], "extract", "complete", {"word_count": data["word_count"]})
    print(f"[stage1_extract] {data['word_count']} words -> {out_path}")
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True, help="PDF path or URL")
    parser.add_argument("--project", required=True)
    args = parser.parse_args()
    run(args.input, args.project)
