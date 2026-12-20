"""Build a resume .docx from a YAML content file, using v8 (template.docx) as the layout template.

The template's styles, tables and footer are reused, so every version keeps the
same look: Heading 2 role lines with tabbed industry and dates, an italic one-line
company description, and a borderless two-column table of Business / People /
Engineering bullets.

    python build_resume.py content.yaml out.docx

Then export the PDF with LibreOffice (see the README beside this script).
"""

import copy
import re
import sys
from pathlib import Path

import docx
import yaml
from docx.oxml.ns import qn

TEMPLATE = Path(__file__).resolve().parent / "template.docx"


def set_text(paragraph, text):
    """Replace a paragraph's text, keeping the first run's formatting."""
    runs = paragraph.runs
    for run in runs[1:]:
        run._element.getparent().remove(run._element)
    if runs:
        runs[0].text = text
    else:
        paragraph.add_run(text)


def add_runs(paragraph, parts):
    """Fill a paragraph with (text, bold) runs, keeping the first run's formatting."""
    template_run = paragraph.runs[0]._element if paragraph.runs else None
    for run in list(paragraph.runs):
        run._element.getparent().remove(run._element)
    for text, is_bold in parts:
        if template_run is not None:
            element = copy.deepcopy(template_run)
            paragraph._p.append(element)
            run = paragraph.runs[-1]
            run.text = text
        else:
            run = paragraph.add_run(text)
        run.bold = is_bold or None


def bold_parts(text):
    """Split '**name** rest' markup into (text, bold) parts."""
    parts = []
    for index, piece in enumerate(re.split(r"\*\*", text)):
        if piece:
            parts.append((piece, index % 2 == 1))
    return parts


class Builder:
    def __init__(self, template_path):
        self.doc = docx.Document(template_path)
        paragraphs = self.doc.paragraphs
        by_style = {}
        for paragraph in paragraphs:
            by_style.setdefault(paragraph.style.name, paragraph)
        self.title = paragraphs[0]._p
        self.contact = paragraphs[1]._p
        self.summary = paragraphs[2]._p
        self.heading1 = by_style["Heading 1"]._p
        self.heading2 = by_style["Heading 2"]._p
        self.description = paragraphs[5]._p
        self.patents = next(p for p in paragraphs if p.text.startswith("2014\tUS"))._p
        self.empty = next(p for p in paragraphs if not p.text and p.style.name == "Normal")._p
        table = self.doc.tables[1]
        self.table = copy.deepcopy(table._tbl)
        self.row = copy.deepcopy(table.rows[0]._tr)
        self._widen_label_column()
        self.body = self.doc.element.body
        self.sect = self.body.find(qn("w:sectPr"))
        for child in list(self.body):
            if child is not self.sect:
                self.body.remove(child)

    def _widen_label_column(self, extra_twips=160):
        """v8's label column wraps "Engineering" in fonts wider than Helvetica Neue."""
        widths = [
            self.table.find(qn("w:tblGrid")).findall(qn("w:gridCol")),
            [tc.find(qn("w:tcPr")).find(qn("w:tcW")) for tc in self.row.findall(qn("w:tc"))],
        ]
        for label, content in widths:
            label.set(qn("w:w"), str(int(label.get(qn("w:w"))) + extra_twips))
            content.set(qn("w:w"), str(int(content.get(qn("w:w"))) - extra_twips))

    def _append(self, template):
        element = copy.deepcopy(template)
        self.sect.addprevious(element)
        return element

    def _paragraph(self, template, text=None):
        element = self._append(template)
        paragraph = docx.text.paragraph.Paragraph(element, self.doc._body)
        if text is not None:
            set_text(paragraph, text)
        return paragraph

    def header(self, name, contact, summary):
        self._paragraph(self.title, name)
        contact_paragraph = self._paragraph(self.contact)
        set_text(contact_paragraph, contact)
        self._paragraph(self.summary, summary)

    def heading(self, text):
        self._paragraph(self.heading1, text)

    def role(self, role):
        line = f"{role['title']}\t{role['industry']}\t{role['dates']}"
        self._paragraph(self.heading2, line)
        if role.get("description"):
            self._paragraph(self.description, role["description"])
        sections = role.get("sections") or {}
        if not sections:
            return
        table_element = self._append(self.table)
        for row in table_element.findall(qn("w:tr")):
            table_element.remove(row)
        for label, bullets in sections.items():
            row_element = copy.deepcopy(self.row)
            table_element.append(row_element)
            cells = row_element.findall(qn("w:tc"))
            label_paragraph = docx.text.paragraph.Paragraph(
                cells[0].find(qn("w:p")), self.doc._body
            )
            set_text(label_paragraph, label)
            bullet_template = cells[1].findall(qn("w:p"))[0]
            for extra in cells[1].findall(qn("w:p")):
                cells[1].remove(extra)
            for bullet in bullets:
                element = copy.deepcopy(bullet_template)
                cells[1].append(element)
                add_runs(docx.text.paragraph.Paragraph(element, self.doc._body), bold_parts(bullet))
        self._paragraph(self.empty)

    def bullets(self, items):
        """Bulleted lines outside a table, for the products block."""
        table_element = self._append(self.table)
        for row in table_element.findall(qn("w:tr")):
            table_element.remove(row)
        row_element = copy.deepcopy(self.row)
        table_element.append(row_element)
        cells = row_element.findall(qn("w:tc"))
        set_text(docx.text.paragraph.Paragraph(cells[0].find(qn("w:p")), self.doc._body), "")
        bullet_template = cells[1].findall(qn("w:p"))[0]
        for extra in cells[1].findall(qn("w:p")):
            cells[1].remove(extra)
        for item in items:
            element = copy.deepcopy(bullet_template)
            cells[1].append(element)
            add_runs(docx.text.paragraph.Paragraph(element, self.doc._body), bold_parts(item))
        self._paragraph(self.empty)

    def text(self, text):
        paragraph = self._paragraph(self.summary)
        add_runs(paragraph, bold_parts(text))

    def tabbed(self, lines):
        """Tab-separated rows in one paragraph, like v8's Patents."""
        paragraph = self._paragraph(self.patents)
        template_run = paragraph.runs[0]._element
        for run in list(paragraph.runs):
            run._element.getparent().remove(run._element)
        for index, line in enumerate(lines):
            run_element = copy.deepcopy(template_run)
            paragraph._p.append(run_element)
            run = paragraph.runs[-1]
            run.text = line
            if index < len(lines) - 1:
                run.add_break()

    def footer(self, label):
        for section in self.doc.sections:
            for footer in (section.footer, section.first_page_footer, section.even_page_footer):
                for paragraph in footer.paragraphs:
                    for run in paragraph.runs:
                        if "v8" in run.text:
                            run.text = run.text.replace("v8", label)

    def save(self, path):
        self.doc.save(path)


def build(content_path, out_path):
    content = yaml.safe_load(Path(content_path).read_text())
    builder = Builder(TEMPLATE)
    builder.header(content["name"], content["contact"], content["summary"])
    for block in content["blocks"]:
        kind = block["kind"]
        if kind == "heading":
            builder.heading(block["text"])
        elif kind == "role":
            builder.role(block)
        elif kind == "bullets":
            builder.bullets(block["items"])
        elif kind == "text":
            builder.text(block["text"])
        elif kind == "tabbed":
            builder.tabbed(block["lines"])
        else:
            raise ValueError(f"unknown block kind: {kind}")
    builder.footer(content["footer"])
    builder.save(out_path)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: build_resume.py content.yaml out.docx")
    build(sys.argv[1], sys.argv[2])
