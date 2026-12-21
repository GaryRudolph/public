# Building the resume

Each cut of the resume is a YAML file here, built into a Word document on the layout in `template.docx` (v8's styles, no content): role lines with industry and dates, an italic company line, and Business / People / Engineering bullets.

| File | Cut |
| --- | --- |
| [exec.yaml](exec.yaml) | VP Engineering, CTO, director. Builds `Gary-Rudolph-Resume-v9` |
| [em.yaml](em.yaml) | Hands-on engineering manager. Builds `Gary-Rudolph-Resume-v9-EM` |

Build both and export the PDFs:

```fish
python3 -m venv .venv; and .venv/bin/pip install python-docx pyyaml
.venv/bin/python build_resume.py exec.yaml ../Gary-Rudolph-Resume-v9.docx
.venv/bin/python build_resume.py em.yaml ../Gary-Rudolph-Resume-v9-EM.docx
```

Export the PDFs from Word (File, Save As, PDF) so they use Helvetica Neue. LibreOffice also works (`soffice --headless --convert-to pdf`) but substitutes a font, so check both still fit on two pages.

In the YAML, `**text**` is bold, and a bullet containing `: ` needs quotes. Block kinds: `heading`, `role`, `bullets`, `text`, `tabbed` (tab-separated rows, like Patents).
