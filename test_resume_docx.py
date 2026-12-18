from io import BytesIO
from zipfile import ZipFile
from xml.etree import ElementTree
import base64
import unittest
from resume_docx import W,render_docx
from serve import review

class WordExportTests(unittest.TestCase):
    def test_word_archive_and_unicode(self):
        data=render_docx("Sample Name\nPROJECTS\nA & B <example> | తెలుగు\n")
        with ZipFile(BytesIO(data)) as archive:
            self.assertEqual(set(archive.namelist()),{"[Content_Types].xml","_rels/.rels","word/document.xml"})
            root=ElementTree.fromstring(archive.read("word/document.xml"))
            self.assertIn("A & B <example> | తెలుగు",[x.text for x in root.iter(f"{{{W}}}t")])
    def test_no_sample_export_and_real_profile_returns_package(self):
        self.assertNotIn("resume_docx",review({"jd":"Python"}))
        profile={"resume":{"name":"Sample Candidate"},"facts":[{"id":"a","skills":["Python"],"text":"Built an app."}]}
        response=review({"jd":"Python","profile":profile,"export_docx":True})
        self.assertTrue(base64.b64decode(response["resume_docx"]).startswith(b"PK"))
