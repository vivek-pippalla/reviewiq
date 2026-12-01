"""Bounded local document extraction; original upload bytes are never rewritten."""

from io import BytesIO
from pathlib import PurePath
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile

from pypdf.errors import PyPdfError

from app.ingestion_csv import MAX_BYTES, CsvProblem

MAX_TEXT = 2_000_000
MAX_PAGES = 500


def extract_document(filename: str, data: bytes) -> list[tuple[int | None, str]]:
    if not data or len(data) > MAX_BYTES:
        raise CsvProblem("document_size_invalid", 413)
    suffix = PurePath(filename).suffix.lower()
    try:
        if suffix == ".txt":
            value = data.decode("utf-8-sig")
            if "\0" in value:
                raise ValueError("binary text")
            pages: list[tuple[int | None, str]] = [(None, value)]
        elif suffix == ".docx":
            with ZipFile(BytesIO(data)) as archive:
                entries = archive.infolist()
                if len(entries) > 2000 or sum(item.file_size for item in entries) > 2 * MAX_BYTES:
                    raise ValueError("archive limits")
                if any(
                    item.flag_bits & 1 or "vbaproject" in item.filename.lower() for item in entries
                ):
                    raise ValueError("encrypted or macro document")
                xml = archive.read("word/document.xml")
                if (
                    len(xml) > 2 * MAX_BYTES
                    or b"\0" in xml
                    or b"<!DOCTYPE" in xml
                    or b"<!ENTITY" in xml
                ):
                    raise ValueError("unsafe XML")
                root = ElementTree.fromstring(xml)
                ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
                paragraphs = [
                    "".join(node.text or "" for node in paragraph.iter(ns + "t"))
                    for paragraph in root.iter(ns + "p")
                ]
                # DOCX page numbers require layout rendering; never invent them.
                pages = [(None, "\n".join(paragraphs))]
        elif suffix == ".pdf":
            if not data.startswith(b"%PDF-"):
                raise ValueError("invalid PDF signature")
            from pypdf import PdfReader

            reader = PdfReader(BytesIO(data), strict=True)
            if reader.is_encrypted or len(reader.pages) > MAX_PAGES:
                raise ValueError("encrypted or oversized PDF")
            pages = [
                (index + 1, page.extract_text() or "") for index, page in enumerate(reader.pages)
            ]
            if any(not value.strip() for _, value in pages):
                raise ValueError("scan-only or empty PDF page")
        else:
            raise CsvProblem("unsupported_document_type", 415)
        if sum(len(value) for _, value in pages) > MAX_TEXT or not any(
            value.strip() for _, value in pages
        ):
            raise ValueError("document text limits")
        return pages
    except CsvProblem:
        raise
    except (ValueError, KeyError, UnicodeError, BadZipFile, ElementTree.ParseError, PyPdfError):
        raise CsvProblem("document_extraction_failed") from None
