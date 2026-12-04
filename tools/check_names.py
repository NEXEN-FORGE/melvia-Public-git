import ast, builtins, pathlib, sys
root = pathlib.Path('.')
problems = []
for f in root.rglob('*.py'):
    if any(p in f.parts for p in ('migrations', '.venv')) or f.name in ('scripts_check_urls.py',): continue
    tree = ast.parse(f.read_text(encoding='utf8'))
    bound = set(dir(builtins)) | {'__file__', '__name__'}
    for n in ast.walk(tree):
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            for a in n.names: bound.add((a.asname or a.name).split('.')[0])
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            bound.add(n.name)
            if not isinstance(n, ast.ClassDef):
                for a in n.args.args + n.args.kwonlyargs + n.args.posonlyargs: bound.add(a.arg)
                if n.args.vararg: bound.add(n.args.vararg.arg)
                if n.args.kwarg: bound.add(n.args.kwarg.arg)
        elif isinstance(n, ast.Lambda):
            for a in n.args.args: bound.add(a.arg)
            if n.args.vararg: bound.add(n.args.vararg.arg)
        elif isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del)): bound.add(n.id)
        elif isinstance(n, ast.ExceptHandler) and n.name: bound.add(n.name)
    for n in ast.walk(tree):
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and n.id not in bound:
            problems.append((str(f), n.lineno, n.id))
print(problems if problems else 'no undefined names')
