"""Static sanity check (works without Django installed): every {% url 'x' %} in templates and every
reverse('x') in tests must exist in the URLconfs."""
import re, pathlib
root = pathlib.Path(__file__).resolve().parent.parent
names = set()
for f in root.glob("*/urls.py"):
    src = f.read_text(encoding="utf8")
    app = re.search(r'app_name\s*=\s*"(\w+)"', src)
    ns = app.group(1) if app else ""
    for n in re.findall(r'name="(\w+)"', src):
        names.add(f"{ns}:{n}" if ns else n)
    for n in re.findall(r'name=f"\{k\}_(\w+)"', src):
        pass
# dashboard CRUD-generated names
for key in re.findall(r'Crud\("(\w+)"', (root/"dashboard/urls.py").read_text(encoding="utf8")):
    for suf in ("list", "create", "edit", "delete"):
        names.add(f"dashboard:{key}_{suf}")
bad = []
for t in root.glob("templates/**/*.html"):
    for m in re.finditer(r"\{%\s*url\s+'([\w:]+)'", t.read_text(encoding="utf8")):
        if m.group(1) not in names:
            bad.append((str(t.relative_to(root)), m.group(1)))
for t in root.glob("*/tests.py"):
    for m in re.finditer(r'reverse\("([\w:]+)"', t.read_text(encoding="utf8")):
        if m.group(1) not in names:
            bad.append((str(t.relative_to(root)), m.group(1)))
for t in root.glob("*/*.py"):
    for m in re.finditer(r'(?:redirect|reverse)\(\s*"([\w]+:[\w]+)"', t.read_text(encoding="utf8")):
        if m.group(1) not in names:
            bad.append((str(t.relative_to(root)), m.group(1)))
    for m in re.finditer(r'redirect\(f?"(dashboard:\{self\.key\}_\w+)"', t.read_text(encoding="utf8")):
        pass
print("known url names:", len(names))
print("PROBLEMS:", bad if bad else "none")
