"""Guard against a missing or mispackaged frontend even on machines without a browser."""
from html.parser import HTMLParser
from pathlib import Path
import re
import unittest

STATIC=Path(__file__).resolve().parents[1]/"static"


class Assets(HTMLParser):
    def __init__(self):
        super().__init__()
        self.files=[]
        self.ids=[]

    def handle_starttag(self,tag,attrs):
        values=dict(attrs)
        if "id" in values:
            self.ids.append(values["id"])
        if tag in ("script","link"):
            self.files.append(values.get("src") or values.get("href"))


class Frontend(unittest.TestCase):
    def test_self_contained_pages(self):
        for name in ("index.html","holder.html"):
            page=Assets()
            page.feed((STATIC/name).read_text())
            self.assertEqual(len(page.ids),len(set(page.ids)))
            self.assertGreaterEqual(len(page.files),2)
            for url in page.files:
                self.assertRegex(url,r"^/static/[a-z]+\.(js|css)$")
                content=(STATIC/url.split("/")[-1]).read_text()
                self.assertGreater(len(content),1000)
                if url.endswith(".css"):
                    self.assertNotIn("=>",content)
                    self.assertNotIn("@import",content)
                    self.assertEqual(content.count("{"),content.count("}"))
                    self.assertIn("@media",content)
            if name=="holder.html":
                required=set(re.findall(r"(?:byId|set)\('([a-z]+)'",(STATIC/"holder.js").read_text()))
                self.assertTrue(required.issubset(set(page.ids)))

    def test_console_components(self):
        css=(STATIC/"console.css").read_text()
        for selector in (".primary","#rail",".sessions-table",".modal-body",".login-panel",".review-state","--blue"):
            self.assertIn(selector,css)
