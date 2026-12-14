"""Turns src/analysis.py (percent format) into an EXECUTED notebook with text, tables and charts embedded: notebooks/04_segmentation_and_risk_score.ipynb"""
import ast, base64, contextlib, io, json, os, re
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
ROOT = Path(__file__).resolve().parent.parent
cells, cur, kind = [], [], None
for line in (ROOT / "src/analysis.py").read_text().splitlines():
    m = re.match(r"# %%( \[markdown\])?\s*$", line)
    if m:
        if kind: cells.append((kind, "\n".join(cur).strip("\n")))
        kind, cur = ("markdown" if m.group(1) else "code"), []
    else: cur.append(line)
cells.append((kind, "\n".join(cur).strip("\n")))
os.chdir(ROOT / "notebooks"); ns = {"__name__": "__main__", "_KEEP_FIGS": True}; nb, n = [], 0
for k, src in cells:
    lines = src.splitlines(keepends=True)
    if k == "markdown":
        text = "\n".join(l[2:] if l.startswith("# ") else l.lstrip("#") for l in src.splitlines())
        nb.append({"cell_type": "markdown", "metadata": {}, "source": text.splitlines(keepends=True)}); continue
    n += 1; outs = []; buf = io.StringIO(); result = None; tree = ast.parse(src)
    with contextlib.redirect_stdout(buf):
        if tree.body and isinstance(tree.body[-1], ast.Expr):
            exec(compile(ast.Module(tree.body[:-1], []), "cell", "exec"), ns)
            result = eval(compile(ast.Expression(tree.body[-1].value), "cell", "eval"), ns)
        else: exec(compile(tree, "cell", "exec"), ns)
    if buf.getvalue(): outs.append({"output_type": "stream", "name": "stdout", "text": buf.getvalue().splitlines(keepends=True)})
    if result is not None:
        data = {"text/plain": repr(result).splitlines(keepends=True)}
        if hasattr(result, "_repr_html_"): data["text/html"] = result._repr_html_().splitlines(keepends=True)
        outs.append({"output_type": "execute_result", "execution_count": n, "metadata": {}, "data": data})
    for num in plt.get_fignums():
        b = io.BytesIO(); plt.figure(num).savefig(b, format="png", dpi=110); plt.close(num)
        outs.append({"output_type": "display_data", "metadata": {}, "data": {"image/png": base64.b64encode(b.getvalue()).decode(), "text/plain": ["<Figure>"]}})
    nb.append({"cell_type": "code", "metadata": {}, "execution_count": n, "outputs": outs, "source": lines})
out = {"cells": nb, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}, "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}
(ROOT / "notebooks/04_segmentation_and_risk_score.ipynb").write_text(json.dumps(out, indent=1)); print("notebook built:", n, "code cells,", sum(len(c.get("outputs", [])) for c in nb), "outputs")
