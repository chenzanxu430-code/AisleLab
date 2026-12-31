"""Render the matched, per-episode tail-risk diagnostic as a standalone SVG."""


def render(paired):
    records = {(r["fleet"], r["pulse"], r["model"]): r for r in paired
               if r["scope"] == "all" and r["reference"] == "Neural35"}
    navy, slate, teal, red = "#122E46", "#456177", "#007C78", "#BA512F"
    lines = ['<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="646" '
             'viewBox="0 0 1200 646" role="img" aria-labelledby="title desc">',
             "<title id=\"title\">When a faster P95 hides a slower P99</title>",
             "<desc id=\"desc\">Within each fleet and release pattern, count runs with a lower "
             "ordinary P95 than Neural35. The orange segments also have a higher P99. "
             "No such runs occur with Fixed35.</desc>",
             '<rect width="1200" height="646" fill="#F8FAFB"/>',
             '<g font-family="Arial, Helvetica, sans-serif">']

    def label(x, y, text, size=17, color=navy, weight=400, align="start"):
        lines.append(f'<text x="{x}" y="{y}" fill="{color}" font-weight="{weight}" '
                     f'font-size="{size}" text-anchor="{align}">{text}</text>')

    def rect(x, y, w, h, c):
        lines.append(f'<rect x="{x:.2f}" y="{y}" width="{w:.2f}" height="{h}" fill="{c}"/>')

    label(44, 42, "AISLELAB     /     MATCHED EPISODES", 15, teal, 700)
    label(44, 89, "When a faster P95 hides a slower P99", 36, navy, 700)
    label(44, 124, "Each bar counts runs where ordinary orders had a lower P95 than under Neural35.", 19, slate)
    rect(44, 150, 16, 16, teal)
    label(70, 165, "P99 held or fell", 17, navy, 700)
    rect(240, 150, 16, 16, red)
    label(266, 165, "P99 rose", 17, navy, 700)
    label(1154, 165, "Both variants allow up to two reviews.", 16, slate, 400, "end")
    left, scale = 310, .26
    for x, txt in [(44, "ROBOTS"), (140, "RELEASE"), (241, "POLICY")]:
        label(x, 211, txt, 13, slate, 700, "middle" if x == 241 else "start")
    label(980, 211, "P95 WINS", 13, slate, 700, "end")
    label(1154, 211, "WITH P99 LOSS", 13, red, 700, "end")
    for v in range(0, 2001, 500):
        x = left + v*scale
        label(x, 211, f"{v:,}", 13, slate, 400, "middle")
        rect(x, 224, 1, 348, "#DCE5E9")
    for i, (fleet, pulse) in enumerate([(32, 0), (32, 1), (128, 0), (128, 1)]):
        y = 223 + 87*i
        rect(44, y, 1110, 1, "#CFDCE2")
        label(44, y+49, str(fleet), 21, navy, 700)
        label(140, y+48, "Burst" if pulse else "Natural", 16, slate)
        for j, name in enumerate(("Four35", "Fixed35")):
            t = y + 17 + j*34
            row = records[fleet, pulse, name]
            total, bad = row["p95_wins"], row["p95_win_p99_loss"]
            label(282, t+16, name, 16, navy, 700 if j else 400, "end")
            rect(left, t, (total-bad)*scale, 21, teal)
            if bad:
                rect(left+(total-bad)*scale, t, bad*scale, 21, red)
            label(980, t+17, f"{total:,}", 18, navy, 700, "end")
            label(1154, t+17, f"{bad:,}  ({100*bad/total:.1f}%)", 18, red if bad else teal, 700, "end")
    rect(44, 571, 1110, 1, "#CFDCE2")
    label(44, 605, "Per fleet and policy, natural releases cover 23,664 runs and changed bursts cover 19,128 runs.", 16, slate)
    label(44, 629, "Percentages use each policy’s own P95 wins. Fixed35 adds P99 and maximum-delay checks.", 16, slate)
    return "\n".join(lines + ["</g>", "</svg>", ""])
