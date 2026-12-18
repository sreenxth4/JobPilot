"""Single-column Office Open XML résumé; no macros, remote images or external links."""
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
from xml.sax.saxutils import escape
import re

W="http://schemas.openxmlformats.org/wordprocessingml/2006/main"
OFFICE="http://schemas.openxmlformats.org/officeDocument/2006/relationships/"
PACKAGE="http://schemas.openxmlformats.org/package/2006/relationships"
HEADINGS={"SUMMARY","SKILLS","EXPERIENCE","PROJECTS","ADDITIONAL EXPERIENCE","EDUCATION","CERTIFICATIONS"}
ILLEGAL=re.compile(r"[^\x09\x0a\x0d\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]")

def paragraph(line, role):
    text=escape(ILLEGAL.sub("",line))
    formatting={
        "title":'<w:b/><w:sz w:val="36"/>',
        "heading":'<w:b/><w:sz w:val="24"/>',
        "body":'<w:sz w:val="22"/>',
    }[role]
    before=140 if role=="heading" else 0
    return (f'<w:p><w:pPr><w:spacing w:before="{before}" w:after="70"/></w:pPr>'
            f'<w:r><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/>{formatting}</w:rPr>'
            f'<w:t xml:space="preserve">{text}</w:t></w:r></w:p>')

def render_docx(resume):
    lines=[line for line in resume.splitlines() if line.strip()]
    if not lines:
        raise ValueError("No résumé text to export.")
    parts={
        "[Content_Types].xml":'<?xml version="1.0" encoding="UTF-8"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            '</Types>',
        "_rels/.rels":f'<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="{PACKAGE}">'
            f'<Relationship Id="rId1" Type="{OFFICE}officeDocument" Target="word/document.xml"/></Relationships>',
        "word/document.xml":f'<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="{W}"><w:body>'
            + "".join(paragraph(line,"title" if n==0 else "heading" if line in HEADINGS else "body") for n,line in enumerate(lines))
            + '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1000" w:right="1080" w:bottom="1000" w:left="1080"/></w:sectPr></w:body></w:document>',
    }
    buffer=BytesIO()
    with ZipFile(buffer,"w",compression=ZIP_DEFLATED) as archive:
        for name,value in parts.items():
            archive.writestr(name,value.encode("utf-8"))
    return buffer.getvalue()
