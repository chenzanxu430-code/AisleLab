"""Accessible SVG drawn directly from the V38 tables, with no external assets."""
from html import escape
from xml.etree import ElementTree as ET


def render(tables):
    stats = {(r["reference"],r["pulse"],r["measure"]):r for r in tables["stability"]
             if r["scope"]=="test"}
    risk = [r for r in tables["risk"] if r["scope"]=="test" and r["threshold_s"]==240]
    time = {r["reference"]:r for r in tables["time"] if r["scope"]=="test"
            and r["sample"]=="active" and r["model"]=="Main38"}
    order = {(r["model"],r["pulse"]):r for r in tables["orders"]
             if r["scope"]=="test" and r["reference"]=="Carry36"}
    rows = [(r,p) for r in ("Carry36","Main37") for p in (0,1)]
    navy, muted, teal, red = "#122F49","#455D6D","#006D68","#AC3C25"
    pale,rule = "#EFF5F7","#C8D6DD"
    names = ("Natural","Burst")
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="1320" height="828" '
           'viewBox="0 0 1320 828" role="img" aria-labelledby="title description">',
           '<title id="title">Mean performance, rare delays and host runtime for Main38</title>',
           '<desc id="description">A dot represents the improvement in a date-weighted mean. '
           'The horizontal line is a 95 percent month-bootstrap interval. Below, a common '
           'Carry36 exit time anchors the comparison of extreme delays. Timings use the host sample.</desc>']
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
    box(0,0,1320,828,"#FFFFFF")
    box(0,0,1320,108,navy)
    txt(36,45,"Main38 on the 128-robot replay",32,"#FFFFFF",True)
    txt(36,80,"36,531 scenarios outside development    /    8 layouts    /    1 retailer",20,"#C6E5ED")
    txt(1280,45,"V38     /     AISLELAB",18,"#8FDED1",True,"end")
    txt(36,146,"Averages across dates",24,navy,True)
    txt(1280,145,"Right of zero favors Main38. Bars show paired 95% month intervals.",18,muted,False,"end")
    box(32,163,1256,44,pale)
    txt(46,192,"Control",17,muted,True)
    txt(168,192,"Release",17,muted,True)
    for i,(ref,p) in enumerate(rows):
        y = 246+i*48
        txt(46,y,ref,19,navy,True)
        txt(168,y,names[p],18,muted)
        if i==1:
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
        line(start-16,175,start-16,404,rule)
        line(x(0),215,x(0),405,"#808F99",1.6)
        txt(x(0),424,"0",15,muted,False,"middle")
        for i,r in enumerate(series):
            y = 239+i*48
            low,high,value = r["low_025"],r["high_975"],r["estimate"]
            color = signcolor(value)
            line(x(low),y,x(high),y,color,3)
            for limit in (low,high):
                line(x(limit),y-7,x(limit),y+7,color,2)
            svg.append(f'<circle cx="{x(value):.2f}" cy="{y}" r="6" fill="{color}"/>')
            txt(start+311,y+7,f"{value:+.3f}",19,color,True,"end")
    line(32,440,1288,440,rule)
    txt(36,479,"How many orders exited over 240 seconds later than under Carry36?",23,navy,True)
    box(32,495,1256,40,pale)
    txt(46,522,"Release",17,muted,True)
    for end,lab in zip((325,490,660,960,1254),
                       ("Main37","Main38","Change","Main37 worst delay","Main38 worst delay")):
        txt(end,522,lab,17,muted,True,"end")
    for r in risk:
        p = r["pulse"]
        y = 570+40*p
        a,b = r["Main37_orders"],r["Main38_orders"]
        txt(46,y,names[p],19)
        txt(325,y,f"{a:,}",20,navy,False,"end")
        txt(490,y,f"{b:,}",20,navy,True,"end")
        txt(660,y,f"{b-a:+,}",20,signcolor(a-b),True,"end")
        u,v = [order[m,p]["worst_s"] for m in ("Main37","Main38")]
        txt(960,y,f"{u} s",20,navy,False,"end")
        txt(1254,y,f"{v} s",20,signcolor(u-v),True,"end")
    txt(46,643,"Change counts additional delays under Main38. The worst single delay and the frequency can move in different directions.",17,muted)
    line(32,660,1288,660,rule)
    txt(36,700,"Host time per episode",23,navy,True)
    txt(36,735,"297 paired scenarios",18,muted)
    txt(36,764,"4 interleaved runs each",18,muted)
    for x0,ref in ((390,"Carry36"),(694,"Main37"),(998,"Main38")):
        r = time[ref if ref!="Main38" else "Main37"]
        value = r["reference_us" if ref!="Main38" else "mean_us"]
        line(x0-24,682,x0-24,769,rule)
        txt(x0,704,ref,19,muted,True)
        txt(x0,746,f"{value:,.1f} µs",29,navy,True)
    box(0,785,1320,43,pale)
    txt(36,813,"Simulated releases and urgency. Timings include the controller and the plant. Earlier versions used these transaction windows.",17,muted)
    svg.append("</svg>")
    result = "\n".join(svg)+"\n"
    ET.fromstring(result)
    return result
