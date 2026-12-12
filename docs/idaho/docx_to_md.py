"""Turn the exported Idaho doc (Idaho_worked_example.docx) into README.md + img/ so GitHub shows it (added 2026-12-10).

For AI agents: stdlib only. Run ``python docs/idaho/docx_to_md.py`` after re-exporting the docx from the Claude doc
(https://claude.ai/artifact/FGDt4b5G4dgcsJA61MJfdZ). Headings, paragraphs (bold/italic/links), lists, tables and
pictures are kept; anything else is dropped.
"""
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
PR = "{http://schemas.openxmlformats.org/package/2006/relationships}"


def main(src=HERE / "Idaho_worked_example.docx"):
    z = zipfile.ZipFile(src)
    rels = {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read("word/_rels/document.xml.rels")).iter(PR + "Relationship")}
    (HERE / "img").mkdir(exist_ok=True)
    out, n_img = [], 0

    def runs(p):
        nonlocal n_img
        s = []
        for el in p:
            if el.tag == W + "hyperlink":
                t = "".join(x.text or "" for x in el.iter(W + "t"))
                url = rels.get(el.get(R + "id"), "")
                s.append(f"[{t}]({url})" if url else t)
            elif el.tag == W + "r":
                blip = el.find(f".//{A}blip")
                if blip is not None:
                    tgt = rels[blip.get(R + "embed")]
                    n_img += 1
                    name = f"fig{n_img:02d}{Path(tgt).suffix}"
                    (HERE / "img" / name).write_bytes(z.read("word/" + tgt.lstrip("/").replace("word/", "")))
                    s.append(f"![](img/{name})")
                    continue
                t = "".join(x.text or "" for x in el.iter(W + "t"))
                if not t:
                    continue
                rp = el.find(W + "rPr")
                b = rp is not None and rp.find(W + "b") is not None
                i = rp is not None and rp.find(W + "i") is not None
                if b and t.strip():
                    t = f"**{t}**"
                if i and t.strip():
                    t = f"*{t}*"
                s.append(t)
        return "".join(s).strip()

    body = ET.fromstring(z.read("word/document.xml")).find(W + "body")
    for el in body:
        if el.tag == W + "p":
            st = el.find(f"{W}pPr/{W}pStyle")
            style = st.get(W + "val") if st is not None else ""
            txt = runs(el)
            if not txt:
                continue
            m = re.match(r"(?i)heading(\d)|title", style or "")
            if m:
                lvl = int(m.group(1)) if m.group(1) else 1
                out.append("#" * lvl + " " + txt.replace("**", ""))
            elif el.find(f"{W}pPr/{W}numPr") is not None:
                out.append("- " + txt)
            else:
                out.append(txt)
        elif el.tag == W + "tbl":
            rows = []
            for tr in el.iter(W + "tr"):
                rows.append([" ".join(runs(p) for p in tc.iter(W + "p")).replace("|", "\\|") for tc in tr.iter(W + "tc")])
            if rows:
                out.append("| " + " | ".join(rows[0]) + " |")
                out.append("|" + "---|" * len(rows[0]))
                out += ["| " + " | ".join(r) + " |" for r in rows[1:]]
        out.append("")
    head = ("> Exported from the Claude doc \"Drawing Fair Maps: Idaho as a Worked Example\" on 2026-12-10. The editable "
            "original is private to the owner; `Idaho_worked_example.docx` here is the same export with pictures.\n\n")
    (HERE / "README.md").write_text(head + "\n".join(out), encoding="utf-8")
    print(n_img, "pictures,", len(out), "lines")


if __name__ == "__main__":
    main()
