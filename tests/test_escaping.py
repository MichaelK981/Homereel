"""jsString() in static/app.js puts titles into onclick="..." attributes. Run
the real function under Node: build the attribute, HTML-decode it the way a
browser would, execute the handler, and check the title arrives as plain data.
Skipped where Node is not installed (it is not in the image)."""

import re
import shutil
import subprocess
from pathlib import Path

import pytest

APP_JS = Path(__file__).resolve().parent.parent / "static" / "app.js"

CHECK = r"""
const decode = (s) => s.replace(/&(#39|quot|lt|gt|amp);/g,
  (m, e) => ({"#39": "'", quot: '"', lt: "<", gt: ">", amp: "&"}[e]));
const hostile = [`a"><img src=x onerror=alert(1)>`, `x&#39;);alert(1);//`, `It's`,
  `back\\slash'`, "line\nbreak", `"onmouseover="alert(1)`, `&quot;&#39;`,
  "</script>", "u x"];
for (const title of hostile) {
  const attr = `openDetail('show', 'series', '${jsString(title)}')`;
  if (attr.includes('"')) throw new Error("raw quote in attribute for " + JSON.stringify(title));
  let got;
  new Function("openDetail", decode(attr))((a, b, c) => { got = c; });
  if (got !== title) throw new Error("mangled " + JSON.stringify(title) + " -> " + JSON.stringify(got));
}
console.log("ok");
"""


def _function_source(name):
    source = APP_JS.read_text()
    match = re.search(rf"^const {name} = .*?^  \);$", source, re.M | re.S)
    assert match, f"{name} not found in app.js"
    return match.group(0)


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_js_string_cannot_break_out_of_an_onclick_attribute():
    script = "\n".join([_function_source("esc"), _function_source("jsString"), CHECK])
    result = subprocess.run(["node", "-e", script], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "ok"
