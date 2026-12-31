"""Export a self-contained, color-accessible comparison figure without plotting libraries."""
from html import escape


def render(tables):
    color = {"base":"#071827", "panel":"#0e2638", "line":"#2d475b",
             "white":"#f4f8f4", "soft":"#b3c7d4", "good":"#63e5bc",
             "bad":"#ff9d82", "blue":"#8bccff", "gold":"#ffcb73"}
    W, H = 1440, 1096
    elements = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
                f'viewBox="0 0 {W} {H}" role="img" aria-labelledby="headline desc">',
                '<title id="headline">Dispatch comparisons for 128 robots</title>',
                '<desc id="desc">Changes in simulated throughput, energy per order, urgent mean '
                'and ordinary latency against each baseline, followed by a breakdown against '
                'Carry36 for each warehouse layout. Positive changes in throughput and '
                'negative changes in energy or latency are improvements.</desc>',
                '<g font-family="Arial, Helvetica, sans-serif">']
    def txt(x, y, s, size=18, fill="white", weight=400, align="start"):
        elements.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color[fill]}" '
                        f'font-weight="{weight}" text-anchor="{align}">{escape(str(s))}</text>')

    def rect(x, y, w, h, tone, radius=0):
        elements.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" '
                        f'rx="{radius}" fill="{color[tone]}"/>')

    def metric(x, y, v, percent=False, maximize=False):
        positive = v if maximize else -v
        tone = "soft" if abs(v)<1e-9 else "good" if positive>0 else "bad"
        display = f"{v:+.3f}" if abs(v)>=0.0005 else (f"{v:+.1e}" if abs(v)>=1e-9 else "0.000")
        txt(x, y, display+("%" if percent else " s"), 20, tone, 700, "end")

    def header(x, y, name):
        txt(x, y, name, 15, "soft", 700, "end")

    lookup = {(r["scope"], r["pulse"], r["model"], r["reference"]): r for r in tables["paired"]}
    rect(0, 0, W, H, "base")
    txt(46, 42, "AISLELAB    /    37     •     128 ROBOTS     /     192 ORDERS PER SHIFT", 16, "blue", 700)
    txt(46, 94, "Do throughput, energy and urgent latency improve together?", 39, "white", 700)
    txt(46, 129, "Day-weighted changes. Higher throughput helps. Lower energy use and shorter waits help.", 20, "soft")
    txt(1390, 128, "Improved", 17, "good", 700, "end")
    txt(1285, 128, "Worse", 17, "bad", 700, "end")
    rect(36, 153, 1368, 338, "panel", 18)
    txt(58, 190, "Beyond the development subset", 25, "white", 700)
    txt(1380, 189, "36,547 matched scenarios   /   800-step ceiling", 18, "soft", 400, "end")
    txt(58, 227, "MODEL VS REFERENCE", 15, "soft", 700)
    txt(356, 227, "RELEASE", 15, "soft", 700)
    positions = (636, 812, 992, 1182, 1379)
    fields = ("pct_rate", "pct_wh", "delta_rush_s", "delta_p95_s", "delta_p99_s")
    for pos, title in zip(positions, ("THROUGHPUT","Wh / ORDER","URGENT MEAN","ORDINARY P95","ORDINARY P99")):
        header(pos, 227, title)
    for j, (model, ref) in enumerate((("Main37","Fixed35"),("Main37","Carry36"),("Tight37","Carry36"))):
        rect(57, 238+j*80, 1325, 1, "line")
        for pulse in (0, 1):
            y = 268+j*80+pulse*33
            r = lookup["test", pulse, model, ref]
            txt(58, y, f"{model} vs {ref}", 20, "gold" if j==2 else "white", 700)
            txt(356, y, "Burst" if pulse else "Natural", 19, "soft")
            for i, key in enumerate(fields):
                metric(positions[i], y, r[key], i<2, i==0)
    txt(46, 521, "Tight37 is a retrospective stress test using the smaller realized step count of the two controls.", 17, "soft")
    txt(46, 569, "Main37 vs Carry36 in each layout", 26, "white", 700)
    txt(1390, 569, "All 42,792 scenarios, including development", 18, "soft", 400, "end")
    positions = (380, 565, 759, 994, 1180, 1379)
    txt(57, 641, "LAYOUT", 15, "soft", 700)
    txt(238, 606, "NATURAL ARRIVALS", 17, "blue", 700)
    txt(852, 606, "BURST ARRIVALS", 17, "blue", 700)
    for j, title in enumerate(("THROUGHPUT", "Wh / ORDER", "URGENT MEAN")*2):
        header(positions[j], 641, title)
    for i in range(8):
        y = 676+42*i
        if not i%2:
            rect(36, y-27, 1368, 40, "panel", 7)
        txt(58, y, f"{i+1:02}", 20, "white", 700)
        if i>=5:
            txt(110, y, "Transfer", 16, "blue")
        for p in (0, 1):
            r = lookup["layout_"+str(i+1), p, "Main37", "Carry36"]
            for j,k in enumerate(fields[:3]):
                metric(positions[3*p+j], y, r[k], j<2, j==0)
    rect(36, 994, 1368, 1, "line")
    txt(46, 1031, "The development subset uses date IDs 1–120 and layouts 1–5 together. Layouts 6–8 are excluded from this subset.", 17, "soft")
    txt(46, 1064, "One retailer supplies the transaction lines. Travel, priorities, outages and service are simulated. Changes refer to averages.", 17, "soft")
    return "\n".join(elements+["</g>","</svg>",""])
