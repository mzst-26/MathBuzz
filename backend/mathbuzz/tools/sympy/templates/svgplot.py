#a small svg line plot made from sampled points, no matplotlib needed
colours = ["#1d4ed8", "#be185d", "#15803d", "#b45309"]
width = 640
height = 400
margin = 48


#sample a function at n points, values that fail or are not real become gaps
def samplePoints(fn, low, high, n):
    points = []
    for i in range(n):
        x = low + (high - low) * i / (n - 1)
        try:
            y = complex(fn(x))
        except (TypeError, ValueError, ZeroDivisionError, OverflowError):
            points.append([x, None])
            continue
        if abs(y.imag) > 1e-9 or y.real != y.real or abs(y.real) > 1e9:
            points.append([x, None])
            continue
        points.append([round(x, 6), round(y.real, 6)])
    return points


#a nice step for axis ticks
def tickStep(span):
    raw = span / 6
    step = 1.0
    while step * 10 <= raw:
        step *= 10
    while step > raw:
        step /= 10
    for factor in (1, 2, 5, 10):
        if step * factor >= raw:
            return step * factor
    return step


#the y range of every series, cut to the middle values so one spike does not flatten the plot
def yRange(series):
    values = []
    for item in series:
        for point in item["points"]:
            if point[1] is not None:
                values.append(point[1])
    if not values:
        return -1.0, 1.0
    values.sort()
    low = values[int(len(values) * 0.02)]
    top = 0
    if len(values) > 1:
        top = int(len(values) * 0.98) - 1
    high = values[top]
    if high - low < 1e-9:
        return low - 1, high + 1
    pad = (high - low) * 0.08
    return low - pad, high + pad


#escape text for svg
def esc(text):
    return str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


#the svg text of one or more series with axes, ticks and a legend
def plotSvg(series, low, high, title=""):
    ylow, yhigh = yRange(series)

    #screen x of a value
    def sx(x):
        return margin + (x - low) / (high - low) * (width - 2 * margin)

    #screen y of a value
    def sy(y):
        return height - margin - (y - ylow) / (yhigh - ylow) * (height - 2 * margin)

    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" font-family="Helvetica" '
             f'font-size="12"><rect width="{width}" height="{height}" fill="white"/>']
    step = tickStep(high - low)
    tick = step * int(low / step)
    while tick <= high:
        if tick >= low:
            parts.append(f'<line x1="{sx(tick):.1f}" y1="{margin}" x2="{sx(tick):.1f}" y2="{height - margin}" '
                         f'stroke="#e2e8f0"/><text x="{sx(tick):.1f}" y="{height - margin + 16}" '
                         f'text-anchor="middle" fill="#475569">{tick:g}</text>')
        tick += step
    step = tickStep(yhigh - ylow)
    tick = step * int(ylow / step)
    while tick <= yhigh:
        if tick >= ylow:
            parts.append(f'<line x1="{margin}" y1="{sy(tick):.1f}" x2="{width - margin}" y2="{sy(tick):.1f}" '
                         f'stroke="#e2e8f0"/><text x="{margin - 6}" y="{sy(tick) + 4:.1f}" text-anchor="end" '
                         f'fill="#475569">{tick:g}</text>')
        tick += step
    if ylow < 0 < yhigh:
        parts.append(f'<line x1="{margin}" y1="{sy(0):.1f}" x2="{width - margin}" y2="{sy(0):.1f}" stroke="#334155"/>')
    if low < 0 < high:
        parts.append(f'<line x1="{sx(0):.1f}" y1="{margin}" x2="{sx(0):.1f}" y2="{height - margin}" stroke="#334155"/>')
    for i in range(len(series)):
        colour = colours[i % len(colours)]
        path = []
        pen = "M"
        for x, y in series[i]["points"]:
            if y is None or y < ylow - (yhigh - ylow) or y > yhigh + (yhigh - ylow):
                pen = "M"
                continue
            path.append(f"{pen}{sx(x):.1f},{sy(y):.1f}")
            pen = "L"
        parts.append(f'<path d="{" ".join(path)}" fill="none" stroke="{colour}" stroke-width="2.2"/>')
        parts.append(f'<text x="{width - margin}" y="{margin + 16 * i - 8}" text-anchor="end" fill="{colour}">'
                     f'{esc(series[i]["name"])}</text>')
    if title:
        parts.append(f'<text x="{margin}" y="24" font-size="15" fill="#0f172a">{esc(title)}</text>')
    parts.append("</svg>")
    return "".join(parts)
