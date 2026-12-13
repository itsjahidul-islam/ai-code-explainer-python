"""AI Code Explainer - CodeWithJahid. Rule-based explainer built on Python's ast module."""
import ast
import builtins

def src(node):
    return ast.unparse(node)

def explain_stmt(n):
    if isinstance(n, ast.Import):
        return "Loads the module " + ", ".join(a.name for a in n.names) + "."
    if isinstance(n, ast.ImportFrom):
        return f"Loads {', '.join(a.name for a in n.names)} from the module {n.module}."
    if isinstance(n, ast.FunctionDef):
        args = [a.arg for a in n.args.args]
        has_ret = any(isinstance(x, ast.Return) for x in ast.walk(n))
        t = f"Defines a function called '{n.name}' that takes {len(args)} input(s): {', '.join(args) or 'none'}."
        return t + (" It sends a value back." if has_ret else " It does not return a value.")
    if isinstance(n, ast.ClassDef):
        return f"Defines a class called '{n.name}', a blueprint for objects."
    if isinstance(n, ast.Assign):
        name = src(n.targets[0]); v = n.value
        if isinstance(v, ast.Constant):
            return f"Creates a variable '{name}' and stores the value {src(v)}."
        if isinstance(v, (ast.List, ast.Tuple, ast.Dict, ast.Set)):
            return f"Creates '{name}' holding a collection: {src(v)}."
        if isinstance(v, ast.ListComp):
            return f"Builds the list '{name}' with a comprehension, a one-line loop."
        if isinstance(v, ast.Call):
            return f"Calls {src(v.func)}(...) and stores its result in '{name}'."
        return f"Calculates {src(v)} and stores it in '{name}'."
    if isinstance(n, ast.AugAssign):
        return f"Updates '{src(n.target)}' in place: {src(n)}."
    if isinstance(n, ast.For):
        return f"Loops over {src(n.iter)}, calling each item '{src(n.target)}'. The indented lines run once per item."
    if isinstance(n, ast.While):
        return f"Repeats the indented lines while {src(n.test)} is true."
    if isinstance(n, ast.If):
        return f"Checks whether {src(n.test)}. The indented lines run only if it is true."
    if isinstance(n, ast.Return):
        return "Sends back " + (src(n.value) if n.value else "nothing") + " to whoever called the function, and stops."
    if isinstance(n, ast.Try):
        return "Tries the indented block. If an error happens, jumps to the 'except' part instead of crashing."
    if isinstance(n, ast.With):
        what = n.items[0].context_expr
        name = f"the file {src(what.args[0])}" if isinstance(what, ast.Call) and src(what.func) == "open" else src(what)
        return f"Opens {name} safely: it is closed automatically at the end."
    if isinstance(n, ast.Raise):
        return "Raises an error on purpose to stop the program with a message."
    if isinstance(n, ast.Expr) and isinstance(n.value, ast.Call):
        f = src(n.value.func)
        if f == "print":
            return "Prints " + ", ".join(src(a) for a in n.value.args) + " to the screen."
        return f"Calls {f}(...) for its side effect."
    if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str):
        return "A docstring: a note that describes the code."
    if isinstance(n, ast.Pass):
        return "Does nothing (a placeholder)."
    return f"Runs: {src(n)}"

def explain(code):
    notes = []
    def walk(body, depth):
        for n in body:
            notes.append((n.lineno, depth, explain_stmt(n)))
            walk(getattr(n, "body", []), depth + 1)
            if isinstance(n, ast.Try):
                for h in n.handlers:
                    what = "any error" if h.type is None else src(h.type)
                    notes.append((h.lineno, depth + 1, f"If it fails: {what} is caught here."))
                    walk(h.body, depth + 2)
            if getattr(n, "orelse", None):
                notes.append((n.orelse[0].lineno, depth + 1, "Otherwise, these lines run instead."))
                walk(n.orelse, depth + 2)
    walk(ast.parse(code).body, 0)
    return notes

def show(code):
    for ln, depth, text in explain(code):
        print(f"line {ln:>2} {'  ' * depth}{text}")

def loop_depth(code):
    def d(n):
        best = 0
        for c in ast.iter_child_nodes(n):
            best = max(best, d(c))
        return best + 1 if isinstance(n, (ast.For, ast.While)) else best
    return d(ast.parse(code))

def find_issues(code):
    tree = ast.parse(code); out = []
    for n in ast.walk(tree):
        if isinstance(n, ast.FunctionDef):
            for dflt in n.args.defaults:
                if isinstance(dflt, (ast.List, ast.Dict, ast.Set)):
                    out.append((n.lineno, f"'{n.name}' has a mutable default argument; it is shared between calls."))
        if isinstance(n, ast.ExceptHandler) and n.type is None:
            out.append((n.lineno, "Bare 'except:' hides every error, even typos. Name the error."))
        if isinstance(n, ast.Compare) and any(isinstance(o, (ast.Eq, ast.NotEq)) for o in n.ops) \
           and any(isinstance(c, ast.Constant) and c.value is None for c in n.comparators):
            out.append((n.lineno, "Compare with None using 'is None', not '=='."))
        if isinstance(n, ast.Assign):
            for t in n.targets:
                if isinstance(t, ast.Name) and hasattr(builtins, t.id):
                    out.append((n.lineno, f"'{t.id}' hides the built-in '{t.id}'. Pick another name."))
    return sorted(out)

def report(code):
    show(code)
    depth = loop_depth(code)
    print(f"\nLoop nesting depth: {depth}" + ("  (work may grow like n x n)" if depth >= 2 else ""))
    for ln, msg in find_issues(code):
        print(f"WARNING line {ln}: {msg}")

def build_prompt(code, level="beginner"):
    return (f"You are a patient programming teacher. Explain this Python code to a {level}.\n"
            "1) One-sentence summary. 2) Line-by-line walk-through. 3) Bugs or bad habits.\n"
            f"CODE:\n{code}")
