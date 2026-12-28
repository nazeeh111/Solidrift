"""Regenerate the vector comparison figure from all sixteen paired curves."""
import json
from pathlib import Path
import argparse
from io import BytesIO
from statistics import mean

import reportlab
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

HERE = Path(__file__).resolve().parent
STRATEGIES = [
    ('spread', 'Spread', '#124C75', (), 1.7),
    ('batch-qem', 'Batched QEM', '#AC421B', (5, 2.4), 1.35),
    ('generator', 'Generator', '#305E43', (1.5, 1.9), 1.4),
]


def curves(panel):
    traces = []
    for file in sorted((HERE.parent/'benchmarks/results'/panel).glob('*.json')):
        record = json.loads(file.read_text())
        item = {}
        for run in record['runs']:
            y = run['curve'] + [run['faces']] * (48-len(run['curve']))
            item[run['method']] = [100*n/record['initial'] for n in y]
        traces.append(item)
    if len(traces) != 8:
        raise ValueError('incomplete panel')
    return {name: [mean(values) for values in zip(*(t[name] for t in traces))]
            for name, *_ in STRATEGIES}


def draw(file, series):
    fontdir = Path(reportlab.__file__).parent / 'fonts'
    pdfmetrics.registerFont(TTFont('Vera', str(fontdir/'Vera.ttf')))
    pdfmetrics.registerFont(TTFont('Vera-Bold', str(fontdir/'VeraBd.ttf')))
    pdf = Canvas(file, pagesize=(462, 162), invariant=True, pageCompression=1,
                 initialFontName='Vera')
    pdf.setTitle('Remaining input faces after each trial')
    ink, grid = HexColor('#172433'), HexColor('#D6DDE2')
    for x, panel, label in [(30, 'ripple', 'Rippled'), (262, 'barrel', 'Barrel')]:
        width, height, y = 190, 92, 33
        pdf.setFillColor(ink)
        pdf.setFont('Vera-Bold', 10)
        pdf.drawString(x, 131, label)
        pdf.setFont('Vera', 8.3)
        pdf.setLineWidth(.45)
        pdf.setStrokeColor(grid)
        for pct in (0,25,50,75,100):
            level = y + pct * height / 100
            pdf.line(x,level,x+width,level)
            pdf.drawRightString(x-4,level-2.6,f'{pct}%')
        for num in (1,12,24,36,48):
            pos = x+(num-1)*width/47
            pdf.line(pos,y-2,pos,y)
            pdf.drawCentredString(pos,y-13,str(num))
        pdf.drawCentredString(x+width/2,6,'Trial')
        for (name, _, color, pattern, linewidth) in reversed(STRATEGIES):
            pdf.setLineWidth(linewidth)
            pdf.setStrokeColor(HexColor(color))
            pdf.setDash(pattern)
            data = series[panel][name]
            path = pdf.beginPath()
            path.moveTo(x, y+data[0]*height/100)
            for i in range(1, len(data)):
                path.lineTo(x+i*width/47, y+data[i]*height/100)
            pdf.drawPath(path)
        pdf.setDash([])
    pdf.setFont('Vera',9.3)
    for x, (_, name, color, dash, width) in zip((95,184,304), STRATEGIES):
        pdf.setStrokeColor(HexColor(color))
        pdf.setLineWidth(width)
        pdf.setDash(dash)
        pdf.line(x,153,x+23,153)
        pdf.drawString(x+28,150,name)
    pdf.save()


def outline(points):
    """Convex projection of a tetrahedron, dropping collinear interior points."""
    def chain(pts):
        result = []
        for x, y in pts:
            while len(result) >= 2:
                (a,b), (c,d) = result[-2:]
                if (c-a)*(y-b) > (d-b)*(x-a):
                    break
                result.pop()
            result.append((x,y))
        return result
    pts = sorted(set(points))
    return chain(pts)[:-1] + chain(pts[::-1])[:-1]


def geometry(target):
    """Draw actual input projections and the measured limits of polygon vertices."""
    root = HERE.parent/'examples/omission/minimum'
    data = json.loads((root/'trace.json').read_bytes())
    observed = json.loads((root/'extent.json').read_bytes())
    assert len(observed) == 2 and observed[0]['solvers'] == observed[1]['solvers']
    bounds = observed[0]['solvers']['FLOAT']['bounds']
    a, b = [m['vertices'] for m in data['witness']]
    assert bounds == [[min(c),max(c)] for c in zip(*a)]
    probe = data['signature']['probe']
    pdf = Canvas(target, pagesize=(462, 179), invariant=True, pageCompression=1,
                 initialFontName='Vera')
    pdf.setTitle('Orthographic projections of the minimum Boolean inputs')
    ink, faint = HexColor('#172433'), HexColor('#CBD3DA')
    colors = [(HexColor('#963814'),HexColor('#F6D2BA')),
              (HexColor('#055E76'),HexColor('#B4E4ED'))]
    pdf.setFont('Vera',8.4)
    for i, (x, label) in enumerate([(47,'Input A'),(116,'Input B')]):
        pdf.setFillColor(colors[i][1])
        pdf.setStrokeColor(colors[i][0])
        pdf.rect(x,166,12,7,stroke=1,fill=1)
        pdf.setFillColor(ink)
        pdf.drawString(x+17,166,label)
    pdf.setStrokeColor(ink)
    pdf.setDash([3,2])
    pdf.line(184,169,203,169)
    pdf.setDash([])
    pdf.drawString(209,166,'FLOAT output bounds')
    pdf.circle(339,169,2.45,fill=1,stroke=0)
    pdf.drawString(347,166,'Probe')
    for left, axis, label in [(28,1,'y'),(260,2,'z')]:
        scale, bottom = 3.47, 25
        low = 16 if axis == 1 else -16
        top = low+36
        x = lambda u: left+(u+35)*scale
        y = lambda v: bottom+(v-low)*scale
        pdf.setFont('Vera',8)
        pdf.setStrokeColor(faint)
        pdf.setLineWidth(.4)
        pdf.rect(x(-35),y(low),55*scale,36*scale)
        for u in (-30,-20,-10,0,10,20):
            pdf.line(x(u),y(low),x(u),y(top))
            pdf.drawCentredString(x(u),y(low)-10,str(u))
        for v in range(20 if axis==1 else -10,top+1,10):
            pdf.line(x(-35),y(v),x(20),y(v))
            pdf.drawRightString(x(-35)-4,y(v)-2.6,str(v))
        pdf.drawCentredString(x(-7.5),3,'x')
        pdf.setFont('Vera-Bold',9)
        pdf.drawString(x(-35)+2,y(top)+3,label)
        for idx, mesh in enumerate((a,b)):
            pts = outline([(x(p[0]),y(p[axis])) for p in mesh])
            polygon = pdf.beginPath()
            polygon.moveTo(*pts[0])
            for point in pts[1:]:
                polygon.lineTo(*point)
            polygon.close()
            pdf.setLineWidth(1)
            pdf.setStrokeColor(colors[idx][0])
            pdf.setFillColor(colors[idx][1])
            pdf.drawPath(polygon,fill=1,stroke=1)
        pdf.setStrokeColor(ink)
        pdf.setFillColor(ink)
        pdf.setLineWidth(.85)
        pdf.setDash([3,2])
        (xmin,xmax), (vmin,vmax) = bounds[0],bounds[axis]
        pdf.rect(x(xmin),y(vmin),scale*(xmax-xmin),scale*(vmax-vmin))
        pdf.setDash([])
        pdf.circle(x(probe[0]),y(probe[axis]),2.45,fill=1,stroke=0)
    pdf.save()


if __name__ == '__main__':
    series = {name: curves(name) for name in ('ripple','barrel')}
    for key, values in series.items():
        print(key, {name: round(mean(y), 3) for name, y in values.items()})
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    check = parser.parse_args().check
    for name, maker in [('curves.pdf', lambda dst: draw(dst,series)), ('tetrahedra.pdf',geometry)]:
        buf = BytesIO()
        maker(buf)
        if check:
            if buf.getvalue() != (HERE/name).read_bytes():
                raise SystemExit('plot differs from reference, check ReportLab version')
        else:
            (HERE/name).write_bytes(buf.getvalue())
