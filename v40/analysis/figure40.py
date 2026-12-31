"""Accessible SVG drawn directly from the V40 tables, with no external assets."""
from html import escape
from xml.etree import ElementTree as ET


def render(tables):
    stats = {(r["reference"],r["pulse"],r["measure"]):r for r in tables["stability"]
             if r["scope"]=="test"}
    time = {r["reference"]:r for r in tables["time"] if r["scope"]=="test"
            and r["sample"]=="active" and r["model"]=="Main40"}
    rows = [(r,p) for r in ("Main38","Main39","Fixed39") for p in (0,1)]
    navy, muted, teal, red = "#122F49","#455D6D","#006D68","#AC3C25"
    pale,rule = "#EFF5F7","#C8D6DD"
    names = ("Natural","Burst")
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="1320" height="924" '
           'viewBox="0 0 1320 924" role="img" aria-labelledby="title description">',
           '<title id="title">Mean performance, extreme delays and host runtime for Main40</title>',
           '<desc id="description">A dot represents the improvement in a date-weighted mean. '
           'Lines show 95 percent month-bootstrap intervals. The second section shows '
           'exit delays above four minutes. Timings use the smaller host sample.</desc>']
    def box(x,y,w,h,c):
        svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{c}"/>')
    def line(x1,y1,x2,y2,c,width=1):
        svg.append(f'<line x1="{x1:.2f}" y1="{y1}" x2="{x2:.2f}" y2="{y2}" '
                   f'stroke="{c}" stroke-width="{width}"/>')
    def txt(x,y,s,size=18,c=navy,bold=False,align="start"):
        weight = "bold" if bold else "normal"
        svg.append(f'<text x="{x:.2f}" y="{y}" text-anchor="{align}" font-family="Arial, sans-serif" '
                   f'font-weight="{weight}" font-size="{size}" fill="{c}">{escape(str(s))}</text>')
    def signcolor(value):
        return teal if value>0 else red if value<0 else muted
    box(0,0,1320,924,"#FFFFFF")
    box(0,0,1320,108,navy)
    txt(36,45,"Main40 on the 128-robot replay",32,"#FFFFFF",True)
    txt(36,80,"36,437 scenarios outside development    /    8 layouts    /    1 retailer",20,"#C6E5ED")
    txt(1280,45,"V40     /     AISLELAB",18,"#8FDED1",True,"end")
    txt(36,146,"Averages across dates",24,navy,True)
    txt(1280,145,"Right of zero favors Main40. Bars show paired 95% month intervals.",18,muted,False,"end")
    box(32,163,1256,44,pale)
    txt(46,192,"Control",17,muted,True)
    txt(168,192,"Release",17,muted,True)
    for i,(ref,p) in enumerate(rows):
        y = 246+i*48
        txt(46,y,ref,19,navy,True)
        txt(168,y,names[p],18,muted)
        if i in (1,3):
            line(34,y+15,1286,y+15,rule)
    for k,(key,label) in enumerate([("throughput_gain_pct","Throughput gain (%)"),
                                    ("energy_saving_pct","Energy saved (%)"),
                                    ("urgent_saved_s","Urgent time saved (s)")]):
        start = 292+334*k
        series = [stats[r,p,key] for r,p in rows]
        lo = min(0.,*(r["low_025"] for r in series),*(r["estimate"] for r in series))
        hi = max(0.,*(r["high_975"] for r in series),*(r["estimate"] for r in series))
        span = max(hi-lo,.001)
        def x(v):
            return start+9+(v-lo)*206/span
        txt(start,192,label,18,navy,True)
        line(start-16,175,start-16,500,rule)
        line(x(0),215,x(0),501,"#808F99",1.6)
        txt(x(0),520,"0",15,muted,False,"middle")
        for i,r in enumerate(series):
            y = 239+i*48
            low,high,value = r["low_025"],r["high_975"],r["estimate"]
            color = signcolor(value)
            line(x(low),y,x(high),y,color,3)
            for limit in (low,high):
                line(x(limit),y-7,x(limit),y+7,color,2)
            svg.append(f'<circle cx="{x(value):.2f}" cy="{y}" r="6" fill="{color}"/>')
            txt(start+311,y+7,f"{value:+.3f}",19,color,True,"end")
    svg.append('<g transform="translate(0,96)">')
    line(32,440,1288,440,rule)
    txt(36,479,"Orders exiting over 240 seconds later than under Carry36",23,navy,True)
    metrics = {(r["model"],r["pulse"]):r for r in tables["orders"]
               if r["scope"]=="test" and r["reference"]=="Carry36"}
    box(32,495,1256,40,pale)
    txt(46,522,"Release",17,muted,True)
    for end,lab in zip((325,490,660,960,1254),
                       ("Main38","Main39","Fixed39","Main40","Change vs Main39")):
        txt(end,522,lab,17,muted,True,"end")
    for p in (0,1):
        y = 570+40*p
        a,b,c,d = [metrics[m,p]["orders_gt_240s"] for m in ("Main38","Main39","Fixed39","Main40")]
        txt(46,y,names[p],19)
        txt(325,y,f"{a:,}",20,navy,False,"end")
        txt(490,y,f"{b:,}",20,navy,False,"end")
        txt(660,y,f"{c:,}",20,navy,False,"end")
        txt(960,y,f"{d:,}",20,navy,True,"end")
        txt(1254,y,f"{d-b:+,}",20,signcolor(b-d),True,"end")
    txt(46,643,"All columns use the original order IDs and a common reference. A negative change means fewer delays above four minutes.",17,muted)
    line(32,660,1288,660,rule)
    txt(36,700,"Host time per episode",23,navy,True)
    txt(36,735,"291 pairs, 4 runs each",18,muted)
    txt(36,764,"Main39 uses its original code",18,muted)
    for x0,ref in ((390,"Main39"),(694,"NoFast40"),(998,"Main40")):
        r = time[ref if ref!="Main40" else "Main38"]
        value = r["reference_us" if ref!="Main40" else "mean_us"]
        line(x0-24,682,x0-24,769,rule)
        txt(x0,704,ref,19,muted,True)
        txt(x0,746,f"{value:,.1f} µs",29,navy,True)
    box(0,785,1320,43,pale)
    txt(36,813,"Simulated releases and urgency. Timings include the controller and the plant. Earlier versions used these transaction windows.",17,muted)
    svg.append("</g></svg>")
    result = "\n".join(svg)+"\n"
    ET.fromstring(result)
    return result
