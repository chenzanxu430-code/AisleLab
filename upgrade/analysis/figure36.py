"""Small dependency-free vector figure for the public benchmark."""


def render(means, paired, reviews):
    delta = {(r["fleet"], r["pulse"], r["model"]): r for r in paired
             if r["scope"] == "all" and r["reference"] == "Fixed35"}
    raw = {(r["fleet"], r["pulse"], r["model"]): r for r in reviews if r["scope"] == "all"}
    ink, muted, blue, teal, rust = "#102F46", "#456176", "#3465A4", "#007870", "#A7442C"
    lines = ['<svg xmlns="http://www.w3.org/2000/svg" width="1240" height="760" '
             'viewBox="0 0 1240 760" role="img" aria-labelledby="title desc">',
             '<title id="title">Two uses of a cached simulator result</title>',
             '<desc id="desc">Branch steps saved relative to Fixed35 by caching alone or '
             'by reinvesting savings in a third review. The lower table compares the same '
             'additional review with and without per-order limits.</desc>',
             '<rect width="1240" height="760" fill="#F8FAFB"/>',
             '<g font-family="Arial, Helvetica, sans-serif">']

    def label(x, y, content, size=17, color=ink, weight=400, align="start"):
        lines.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
                     f'fill="{color}" text-anchor="{align}">{content}</text>')

    def box(x, y, w, h, color):
        lines.append(f'<rect x="{x:.2f}" y="{y}" width="{w:.2f}" height="{h}" fill="{color}"/>')

    def right(x, y, text, color=ink, weight=400, size=17):
        label(x, y, text, size, color, weight, "end")

    def rule(y):
        box(42, y, 1156, 1, "#CBD9E2")

    rows = [(32, 0), (32, 1), (128, 0), (128, 1)]
    label(42, 39, "AISLELAB    /    V36     •     MATCHED REPLAY", 15, teal, 700)
    label(42, 83, "Two uses of a cached simulator result", 37, ink, 700)
    label(42, 116, "Cache36 skips a duplicate simulation. Carry36 can spend the saved steps on one more review.", 19, muted)
    box(42, 141, 15, 15, blue)
    label(68, 155, "Cache36", 17, blue, 700)
    box(180, 141, 15, 15, teal)
    label(206, 155, "Carry36", 17, teal, 700)
    right(1198, 155, "Step savings use equal weight per trading date.", muted, size=16)
    label(42, 190, "ROBOTS", 13, muted, 700)
    label(141, 190, "RELEASE", 13, muted, 700)
    label(288, 190, "BRANCH STEPS SAVED VS FIXED35", 13, muted, 700)
    for x, title in [(873, "SCENARIOS"), (1040, "THIRD REVIEWS"), (1198, "ACCEPTED")]:
        right(x, 190, title, muted, 700, 13)
    peak = max(delta[n, p, m]["steps_saved_pct"] for n, p in rows for m in ("Cache36", "Carry36"))
    scale = 365 / peak
    for i, (n, p) in enumerate(rows):
        y = 202 + 61*i
        rule(y)
        label(42, y+37, str(n), 21, ink, 700)
        label(141, y+37, "Burst" if p else "Natural", 17, muted)
        for j, (name, color) in enumerate((("Cache36", blue), ("Carry36", teal))):
            val = delta[n, p, name]["steps_saved_pct"]
            width = val * scale
            box(288, y+10+23*j, width, 17, color)
            label(round(297+width, 2), y+24+23*j, f"{val:.2f}%", 16, color, 700)
        r = raw[n, p, "Carry36"]
        for x, field in [(873, "runs"), (1040, "attempts"), (1198, "accepted")]:
            right(x, y+37, f"{r[field]:,}", teal if field == "accepted" else ink, 700, 18)
    rule(446)
    label(42, 487, "What changes when each order has a delay limit?", 25, ink, 700)
    label(42, 517, "Free36 and Carry36 spend the same steps. Carry36 allows no urgent delay and up to 10 seconds per ordinary order.", 17, muted)
    label(42, 554, "POLICY", 13, muted, 700)
    for x, title in [(325, "ACCEPTED"), (535, "EARLIER ORDERS"), (730, "LATER ORDERS"),
                     (960, "LATER URGENT"), (1198, "WORST DELAY")]:
        right(x, 554, title, muted, 700, 13)
    for i, (name, color) in enumerate((("Free36", rust), ("Carry36", teal))):
        y = 566 + 48*i
        rule(y)
        label(42, y+31, name, 19, color, 700)
        subset = [raw[n, p, name] for n, p in rows]
        for x, field in [(325, "accepted"), (535, "earlier_orders"), (730, "later_orders"),
                         (960, "later_urgent")]:
            right(x, y+31, f"{sum(r[field] for r in subset):,}", ink, 400, 19)
        right(1198, y+31, f"{max(r['worst_delay_s'] for r in subset):,} s", color, 700, 19)
    rule(662)
    runs = sum(raw[n, p, "Carry36"]["runs"] for n, p in rows)
    label(42, 699, f"Counts pool {runs:,} matched scenarios. Earlier and later refer to conveyor exit times relative to Fixed35.", 16, muted)
    label(42, 727, "A recorded order can appear in multiple scenarios. Branch steps count simulated ticks. Wall time can differ.", 16, muted)
    return "\n".join(lines + ["</g>", "</svg>", ""])
