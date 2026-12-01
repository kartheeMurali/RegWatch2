"""Preview clause split patterns on generated sample PDFs (without indexing)."""
import re
from pathlib import Path
from pypdf import PdfReader

CLAUSE_PATTERNS = [
    ("Para X.Y", re.compile(r"^(Para\s+\d+(?:\.\d+)*)\s*[:.\-]?\s*(.+)$", re.MULTILINE)),
    ("Clause X(a)", re.compile(r"^(Clause\s+\d+\([a-z0-9]+\))\s*[:.\-]?\s*(.+)$", re.MULTILINE)),
    ("Numbered X.Y", re.compile(r"^(\d+\.\d+(?:\.\d+)?)\s*[:.\-]?\s*(.+)$", re.MULTILINE)),
]

samples_dir = Path(__file__).resolve().parent.parent / "samples"
for pdf_path in sorted(samples_dir.glob("*.pdf")):
    reader = PdfReader(str(pdf_path))
    full_pages = [(i + 1, page.extract_text() or "") for i, page in enumerate(reader.pages)]
    joined = "\n".join(text for _, text in full_pages)
    counts = {name: len(pat.findall(joined)) for name, pat in CLAUSE_PATTERNS}
    print(f"{pdf_path.name}: pages={len(full_pages)}, matches={counts}")
    for name, pat in CLAUSE_PATTERNS:
        samples = pat.findall(joined)[:2]
        if samples:
            for ref, snippet in samples:
                print(f"  [{name}] {ref} -> {snippet[:75]}...")
