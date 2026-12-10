"""Document content and embedded image extraction for PDF, PPTX, and DOCX files."""

import hashlib
import io
from pathlib import Path

import pymupdf
from docx import Document as DocxDocument
from PIL import Image
from pptx import Presentation

from ..config import IMAGES_DIR
from ..models import DocumentStats, ImageDescriptionItem


MAX_IMAGES_PER_DOC = 12
MIN_IMAGE_DIMENSION = 48
MIN_IMAGE_BYTES = 800


def _save_unique_image(
    raw_bytes: bytes,
    job_id: str,
    index: int,
    location: str,
    seen_hashes: set[str],
    job_img_dir: Path,
) -> ImageDescriptionItem | None:
    """Validate, deduplicate, normalize to PNG, and persist an extracted image."""
    if not raw_bytes or len(raw_bytes) < MIN_IMAGE_BYTES:
        return None

    digest = hashlib.sha256(raw_bytes).hexdigest()
    if digest in seen_hashes:
        return None

    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            width, height = img.size
            if width < MIN_IMAGE_DIMENSION or height < MIN_IMAGE_DIMENSION:
                return None
            seen_hashes.add(digest)
            if img.mode not in ("RGB", "RGBA"):
                img = img.convert("RGB")
            filename = f"image_{index:03d}.png"
            out_path = job_img_dir / filename
            img.save(out_path, format="PNG")
    except Exception:
        return None

    return ImageDescriptionItem(
        image_id=f"img-{index:03d}",
        filename=filename,
        location=location,
        url=f"/api/jobs/{job_id}/images/{filename}",
        status="pending",
    )


def _extract_pdf(
    file_path: Path, job_id: str, job_img_dir: Path, extract_images: bool = True
) -> tuple[str, int, str, list[ImageDescriptionItem]]:
    doc = pymupdf.open(str(file_path))
    if doc.is_encrypted:
        doc.close()
        raise ValueError("This PDF is password-protected. Please upload an unencrypted PDF.")

    pages_text: list[str] = []
    images: list[ImageDescriptionItem] = []
    seen_hashes: set[str] = set()
    img_counter = 1

    try:
        page_count = len(doc)
        for page_idx in range(page_count):
            page = doc[page_idx]
            text = (page.get_text("text") or "").strip()
            if text:
                pages_text.append(f"--- Page {page_idx + 1} ---\n{text}")

            if extract_images and len(images) < MAX_IMAGES_PER_DOC:
                for img_info in page.get_images(full=True):
                    if len(images) >= MAX_IMAGES_PER_DOC:
                        break
                    xref = img_info[0]
                    base_img = doc.extract_image(xref)
                    raw_bytes = base_img.get("image", b"")
                    item = _save_unique_image(
                        raw_bytes=raw_bytes,
                        job_id=job_id,
                        index=img_counter,
                        location=f"Page {page_idx + 1}",
                        seen_hashes=seen_hashes,
                        job_img_dir=job_img_dir,
                    )
                    if item:
                        images.append(item)
                        img_counter += 1
    finally:
        doc.close()

    return "\n\n".join(pages_text), page_count, "pages", images


def _extract_pptx(
    file_path: Path, job_id: str, job_img_dir: Path, extract_images: bool = True
) -> tuple[str, int, str, list[ImageDescriptionItem]]:
    prs = Presentation(str(file_path))
    slides_text: list[str] = []
    images: list[ImageDescriptionItem] = []
    seen_hashes: set[str] = set()
    img_counter = 1

    for slide_idx, slide in enumerate(prs.slides, start=1):
        parts: list[str] = []
        for shape in slide.shapes:
            if shape.has_text_frame:
                txt = "\n".join(p.text.strip() for p in shape.text_frame.paragraphs if p.text.strip())
                if txt:
                    parts.append(txt)
            if shape.has_table:
                table_rows = []
                for row in shape.table.rows:
                    cells = [c.text.strip() for c in row.cells if c.text.strip()]
                    if cells:
                        table_rows.append(" | ".join(cells))
                if table_rows:
                    parts.append("\n".join(table_rows))
            if extract_images and hasattr(shape, "image") and len(images) < MAX_IMAGES_PER_DOC:
                try:
                    raw_bytes = shape.image.blob
                    item = _save_unique_image(
                        raw_bytes=raw_bytes,
                        job_id=job_id,
                        index=img_counter,
                        location=f"Slide {slide_idx}",
                        seen_hashes=seen_hashes,
                        job_img_dir=job_img_dir,
                    )
                    if item:
                        images.append(item)
                        img_counter += 1
                except Exception:
                    pass

        if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
            notes = slide.notes_slide.notes_text_frame.text.strip()
            if notes:
                parts.append(f"[Speaker Notes]: {notes}")

        if parts:
            slides_text.append(f"--- Slide {slide_idx} ---\n" + "\n".join(parts))

    return "\n\n".join(slides_text), len(prs.slides), "slides", images


def _extract_docx(
    file_path: Path, job_id: str, job_img_dir: Path, extract_images: bool = True
) -> tuple[str, int, str, list[ImageDescriptionItem]]:
    doc = DocxDocument(str(file_path))
    blocks: list[str] = []

    for para in doc.paragraphs:
        text = para.text.strip()
        if text:
            style_name = (para.style.name or "") if para.style else ""
            if style_name.startswith("Heading"):
                blocks.append(f"## {text}")
            else:
                blocks.append(text)

    for table in doc.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cells:
                blocks.append(" | ".join(cells))

    images: list[ImageDescriptionItem] = []
    seen_hashes: set[str] = set()
    img_counter = 1

    if extract_images:
        for rel in doc.part.rels.values():
            if len(images) >= MAX_IMAGES_PER_DOC:
                break
            if "image" in rel.reltype:
                try:
                    raw_bytes = rel.target_part.blob
                    item = _save_unique_image(
                        raw_bytes=raw_bytes,
                        job_id=job_id,
                        index=img_counter,
                        location=f"Embedded Figure {img_counter}",
                        seen_hashes=seen_hashes,
                        job_img_dir=job_img_dir,
                    )
                    if item:
                        images.append(item)
                        img_counter += 1
                except Exception:
                    continue

    section_count = max(1, len(doc.sections))
    return "\n\n".join(blocks), section_count, "sections", images


def extract_document_content(
    file_path: Path,
    file_type: str,
    job_id: str,
    extract_images: bool = True,
) -> tuple[str, DocumentStats, list[ImageDescriptionItem]]:
    """Extract text, stats, and embedded images from PDF, PPTX, or DOCX."""
    job_img_dir = IMAGES_DIR / job_id
    if extract_images:
        job_img_dir.mkdir(parents=True, exist_ok=True)

    ext = file_type.lower()
    if ext == ".pdf":
        text, count, unit_label, images = _extract_pdf(file_path, job_id, job_img_dir, extract_images)
    elif ext == ".pptx":
        text, count, unit_label, images = _extract_pptx(file_path, job_id, job_img_dir, extract_images)
    elif ext == ".docx":
        text, count, unit_label, images = _extract_docx(file_path, job_id, job_img_dir, extract_images)
    else:
        raise ValueError(f"Unsupported file type '{file_type}'. Allowed types: .pdf, .pptx, .docx")

    cleaned_text = text.strip()
    if not cleaned_text and not images:
        raise ValueError(
            "No readable text or images could be extracted from this file. "
            "If this is a scanned PDF without embedded text, please run OCR or upload a text-based PDF/DOCX/PPTX."
        )

    words = cleaned_text.split()
    stats = DocumentStats(
        pages_or_slides=count,
        unit_label=unit_label,
        word_count=len(words),
        char_count=len(cleaned_text),
        image_count=len(images),
    )
    return cleaned_text, stats, images
