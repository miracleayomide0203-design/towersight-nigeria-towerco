"""Shared Power BI report primitives (legacy report.json visualContainers), reused from earlier projects."""
import json
import shutil
import uuid

from src import config as C

AUTHOR = "Olumuyiwa Ayomide Olorunfemi"
OR, BLK, CARD, GREY = "#DB2777", "#2A0E5E", "#FFFFFF", "#6E6487"
W, H = 1280, 720


def lit(v):
    return {"expr": {"Literal": {"Value": v}}}


def color(c):
    return {"solid": {"color": lit(f"'{c}'")}}


def col(t, c):
    return ("col", t, c)


def mea(t, m):
    return ("mea", t, m)


def agg(t, c, fn):
    return ("agg", t, c, fn)


class Q:
    """Build prototypeQuery + projections."""
    def __init__(self):
        self.src, self.sel, self.proj = {}, [], {}

    def alias(self, t):
        if t not in self.src:
            self.src[t] = f"t{len(self.src)}"
        return self.src[t]

    def add(self, role, f, active=False):
        kind, t = f[0], f[1]
        s = {"SourceRef": {"Source": self.alias(t)}}
        if kind == "col":
            ref = f"{t}.{f[2]}"
            item = {"Column": {"Expression": s, "Property": f[2]}, "Name": ref, "NativeReferenceName": f[2]}
        elif kind == "mea":
            ref = f"{t}.{f[2]}"
            item = {"Measure": {"Expression": s, "Property": f[2]}, "Name": ref, "NativeReferenceName": f[2]}
        else:
            fn = {"sum": 0, "avg": 1, "min": 3, "max": 4}[f[3]]
            ref = f"{f[3].capitalize()}({t}.{f[2]})"
            item = {"Aggregation": {"Expression": {"Column": {"Expression": s, "Property": f[2]}}, "Function": fn},
                    "Name": ref, "NativeReferenceName": f[2]}
        if ref not in [x["Name"] for x in self.sel]:
            self.sel.append(item)
        p = {"queryRef": ref}
        if active:
            p["active"] = True
        self.proj.setdefault(role, []).append(p)
        return self

    def query(self):
        return {"Version": 2, "From": [{"Name": a, "Entity": t, "Type": 0} for t, a in self.src.items()], "Select": self.sel}


Z = [0]


def container(x, y, w, h, single):
    Z[0] += 1
    name = uuid.uuid4().hex[:20]
    cfg = {"name": name, "layouts": [{"id": 0, "position": {"x": x, "y": y, "z": Z[0], "width": w, "height": h, "tabOrder": Z[0]}}],
           "singleVisual": single}
    return {"x": x, "y": y, "z": Z[0], "width": w, "height": h, "config": json.dumps(cfg), "filters": "[]"}


def vc(title=None, bg=CARD, title_color=BLK):
    o = {"background": [{"properties": {"show": lit("true"), "color": color(bg), "transparency": lit("0D")}}],
         "border": [{"properties": {"show": lit("false")}}],
         "visualHeader": [{"properties": {"show": lit("false")}}]}
    if title:
        o["title"] = [{"properties": {"show": lit("true"), "text": lit("'" + title.replace("'", "''") + "'"),
                                      "fontColor": color(title_color), "fontSize": lit("12D"), "bold": lit("true")}}]
    else:
        o["title"] = [{"properties": {"show": lit("false")}}]
    return o


def visual(vtype, roles, title=None, bg=CARD, objects=None, title_color=BLK):
    q = Q()
    for role, fields in roles.items():
        for i, f in enumerate(fields):
            q.add(role, f, active=(role in ("Category", "Rows") and i == 0))
    sv = {"visualType": vtype, "projections": q.proj, "prototypeQuery": q.query(), "drillFilterOtherVisuals": True,
          "vcObjects": vc(title, bg, title_color)}
    if objects:
        sv["objects"] = objects
    return sv


def textbox(runs, bg=None):
    paras = [{"textRuns": [{"value": t, "textStyle": {"fontWeight": "bold" if b else "normal", "fontSize": f"{s}pt",
                                                       "color": c}} for t, s, b, c in line]} for line in runs]
    sv = {"visualType": "textbox", "drillFilterOtherVisuals": True, "objects": {"general": [{"properties": {"paragraphs": paras}}]},
          "vcObjects": {"background": [{"properties": {"show": lit("true" if bg else "false"), **({"color": color(bg), "transparency": lit("0D")} if bg else {})}}]}}
    return sv


def slicer(field, title):
    return visual("slicer", {"Values": [field]}, title, bg="#FFFFFF",
                  objects={"data": [{"properties": {"mode": lit("'Dropdown'")}}], "header": [{"properties": {"show": lit("false")}}]})


