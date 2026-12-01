from io import BytesIO
from zipfile import ZipFile

import pytest
from pypdf import PdfWriter

from app.document_extract import extract_document
from app.ingestion_csv import CsvProblem


def test_text_source_is_unchanged() -> None:
    source = b"First line.\nSecond line."
    assert extract_document("policy.txt", source) == [(None, source.decode())]
    assert source == b"First line.\nSecond line."


def test_docx_paragraphs_have_no_invented_pages() -> None:
    buffer = BytesIO()
    with ZipFile(buffer, "w") as archive:
        archive.writestr(
            "word/document.xml",
            """<w:document
        xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
        <w:body><w:p><w:r><w:t>Policy.</w:t></w:r></w:p></w:body></w:document>""",
        )
    assert extract_document("policy.docx", buffer.getvalue()) == [(None, "Policy.")]


@pytest.mark.parametrize(
    "name,data",
    [
        ("file.exe", b"binary"),
        ("file.txt", b"\xff"),
        ("file.txt", b"\x00"),
        ("file.docx", b"invalid"),
        ("file.pdf", b"%PDF-invalid"),
    ],
)
def test_malformed_inputs_are_sanitized(name: str, data: bytes) -> None:
    with pytest.raises(CsvProblem):
        extract_document(name, data)


def test_scan_only_pdf_is_explicit_failure() -> None:
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    stream = BytesIO()
    writer.write(stream)
    with pytest.raises(CsvProblem, match="document_extraction_failed"):
        extract_document("scan.pdf", stream.getvalue())


def test_pdf_page_provenance_with_extractable_text() -> None:
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    writer = PdfWriter()
    for message in ["Battery manual.", "Contact support."]:
        page = writer.add_blank_page(width=300, height=300)
        font = DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            }
        )
        page[NameObject("/Resources")] = DictionaryObject(
            {NameObject("/Font"): DictionaryObject({NameObject("/F1"): writer._add_object(font)})}
        )
        stream = DecodedStreamObject()
        stream.set_data(f"BT /F1 12 Tf 10 100 Td ({message}) Tj ET".encode())
        page[NameObject("/Contents")] = writer._add_object(stream)
    output = BytesIO()
    writer.write(output)
    pages = extract_document("manual.pdf", output.getvalue())
    assert [number for number, _ in pages] == [1, 2]
    assert "Battery manual." in pages[0][1] and "Contact support." in pages[1][1]
