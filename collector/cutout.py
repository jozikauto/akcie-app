"""Finds the product inside an offer that was cut out of a leaflet page. Needs Pillow.

An offer box holds a product photo, a price tag, text and background. Two simple facts separate them:
1. Background, text and price tag colours come back all over the page. Product colours stay in one place.
2. Background is smooth and runs along the edge of the box.
What is left is scored on a grid of small cells, and the rectangle with the most product wins.
"""
from __future__ import annotations

from collections import Counter

from PIL import Image

THUMB = 240
CELLS = 40              # grid cells along the longer side of the box
FINE = 4                # sample points per cell side for colours
NEED = 0.45             # share of product colour that makes a cell count as product
SMOOTH = (5, 9, 13)     # largest colour step between neighbours in a smooth background, tried in this order
AROUND = 34             # cells looked at outside the box, because boxes sometimes cut the product

# Flat price tag colours of each shop, 4 bits per channel. They are normally found on the page itself;
# this list only helps on pages with one or two big offers (counted over the leaflets of December 2026).
TAGS = {
    "billa": ("fc2", "fc1", "fc3"), "coop": ("e12", "e22", "f82", "f81", "fd0", "fe0"),
    "fresh": ("fe1", "fe2", "000"), "kaufland": ("e12", "d12"), "lidl": ("ff0", "fe0", "fe1", "05a", "059"),
}


def common_colours(page: Image.Image, shop: str = "") -> set:
    """Colours that cover some of at least half of the parts of the page."""
    small = page.resize((max(5, page.width // 2), max(6, page.height // 2)), Image.Resampling.BOX).point(lambda v: v >> 4)
    width, height = small.size
    red, green, blue = (band.tobytes() for band in small.split())
    seen = Counter()
    for j in range(6):
        for i in range(5):
            left, right = i * width // 5, (i + 1) * width // 5
            part = Counter()
            for y in range(j * height // 6, (j + 1) * height // 6):
                a, b = y * width + left, y * width + right
                part.update(zip(red[a:b], green[a:b], blue[a:b]))
            total = part.total()
            seen.update(colour for colour, n in part.items() if n >= total * 0.004)
    tags = {tuple(int(c, 16) for c in tag) for tag in TAGS.get(shop, ())}
    return {colour for colour, n in seen.items() if n >= 15} | tags


def _smooth_background(image: Image.Image, inner: tuple, step: int) -> bytes:
    """Mask (255 = background) of smooth areas that run along the edge of the image or of the inner box."""
    width, height = image.size
    data = list(zip(*(band.tobytes() for band in image.split())))
    label = [0] * len(data)
    x0, y0, x1, y1 = inner
    edges = [[y * width + x for x in range(a, c) for y in (b, d - 1)] + [y * width + x for y in range(b, d) for x in (a, c - 1)]
             for a, b, c, d in ((x0, y0, x1, y1), (0, 0, width, height))]
    names = 0
    for start in edges[0] + edges[1]:
        if label[start]:
            continue
        names += 1
        label[start] = names
        stack = [start]
        while stack:
            at = stack.pop()
            r, g, b = data[at]
            x = at % width
            for near in (at - 1 if x else -1, at + 1 if x < width - 1 else -1, at - width, at + width):
                if 0 <= near < len(data) and not label[near]:
                    r2, g2, b2 = data[near]
                    if -step <= r - r2 <= step and -step <= g - g2 <= step and -step <= b - b2 <= step:
                        label[near] = names
                        stack.append(near)
    found = set()
    for edge in edges:
        found |= {name for name, n in Counter(label[p] for p in edge).items() if name and n >= len(edge) * 0.2}
    return bytes(255 if name in found else 0 for name in label)


def _best_rectangle(grid: list, width: int, area: tuple) -> tuple:
    """(score, rectangle) with the largest sum of value minus NEED."""
    left, top, right, bottom = area
    best = (0, None)
    for y0 in range(top, bottom):
        columns = [0.0] * (right - left)
        for y1 in range(y0, bottom):
            row = y1 * width + left
            run = start = 0
            for n in range(right - left):
                columns[n] += grid[row + n] - NEED
                if run <= 0:
                    run, start = 0, n
                run += columns[n]
                if run > best[0]:
                    best = (run, (left + start, y0, left + n + 1, y1 + 1))
    return best


def _connected(grid: list, width: int, height: int, rect: tuple) -> set:
    """Product cells connected with the rectangle, without thin bridges such as text."""
    solid = set()
    for y in range(height):
        for x in range(width):
            if grid[y * width + x] >= 0.5:
                near = sum(grid[b * width + a] >= 0.5 for b in range(max(0, y - 1), min(height, y + 2))
                           for a in range(max(0, x - 1), min(width, x + 2)))
                if near >= 6:
                    solid.add((x, y))
    x0, y0, x1, y1 = rect
    stack = [c for c in solid if x0 <= c[0] < x1 and y0 <= c[1] < y1]
    found = set(stack)
    while stack:
        x, y = stack.pop()
        for near in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            if near in solid and near not in found:
                found.add(near)
                stack.append(near)
    return found


def _grow(rect: tuple, cells: set, box: tuple, size: tuple, open_edges: tuple, taken: set) -> tuple:
    """Moves each side of the rectangle out to the end of the product (a bottle neck, a part outside the box)."""
    result = list(rect)
    for side in range(4):
        axis, forward = side % 2, side >= 2
        across = 1 - axis
        low, high = rect[across], rect[across + 2]
        count = Counter(c[axis] for c in cells if low <= c[across] < high)
        length = rect[axis + 2] - rect[axis]
        at, step = (rect[side], 1) if forward else (rect[side] - 1, -1)
        outside = None
        in_others = Counter(c[axis] for c in cells & taken if low <= c[across] < high)
        blocked = False
        while 0 <= at < size[axis] and count[at] >= 2:
            inside_box = box[axis] <= at < box[axis + 2]
            if not inside_box and outside is None:
                if count[at] < 0.25 * (high - low):
                    break
                outside = at
            if not inside_box and in_others[at] > 0.3 * count[at]:
                blocked = True
                break
            at += step
        end = at if forward else at + 1
        side_of_box = box[axis + 2] - box[axis]
        # A product that is mostly inside the box can miss only a small part.
        limit = side_of_box * (0.35 if length > 0.45 * side_of_box else 1.2)
        if outside is not None and (blocked or abs(end - box[side]) > limit
                                    or not (0 <= at < size[axis]) and not open_edges[side]):
            end = box[side]                         # no end in sight, or another offer: this is not one product
        elif outside is None and abs(end - rect[side]) > 0.6 * length:
            end = rect[side]
        result[side] = min(max(end, 0), size[axis])
    return tuple(result)


def find_product(page: Image.Image, box: tuple, common: set, others: list = ()) -> tuple | None:
    """Rectangle of the product in page pixels, or None when nothing is clear enough. `box` is in pixels.
    `others` are the boxes of other offers on the page: the product never grows into them."""
    x0, y0, x1, y1 = box
    cell = max(x1 - x0, y1 - y0) / CELLS
    before = [min(int(v / cell), AROUND) for v in (x0, y0)]
    after = [min(int((full - v) / cell), AROUND) for full, v in ((page.width, x1), (page.height, y1))]
    inner = [max(1, round((x1 - x0) / cell)), max(1, round((y1 - y0) / cell))]
    width, height = (before[n] + inner[n] + after[n] for n in (0, 1))
    area = (before[0], before[1], before[0] + inner[0], before[1] + inner[1])
    left, top = x0 - before[0] * cell, y0 - before[1] * cell
    region = page.crop((round(left), round(top), round(left + width * cell), round(top + height * cell)))

    fine = region.resize((width * FINE, height * FINE), Image.Resampling.BOX)
    colours = zip(*(band.tobytes() for band in fine.point(lambda v: v >> 4).split()))
    rare = Image.frombytes("L", fine.size, bytes(0 if c in common else 255 for c in colours))
    half = region.resize((width * 2, height * 2), Image.Resampling.BOX)
    cells = inner[0] * inner[1]
    for step in SMOOTH:
        smooth = Image.frombytes("L", half.size, _smooth_background(half, tuple(v * 2 for v in area), step))
        left_over = rare.copy()
        left_over.paste(0, mask=smooth.resize(fine.size, Image.Resampling.NEAREST))
        tried = [v / 255 for v in left_over.resize((width, height), Image.Resampling.BOX).tobytes()]
        score, found = _best_rectangle(tried, width, area)
        if step == SMOOTH[0]:
            grid, rect = tried, found
        elif found is None or score < 0.06 * cells:
            break                                   # too much is gone, the product was taken for background
        else:
            grid, rect = tried, found
        if rect is None or score < 0.02 * cells:
            return None
        if (rect[2] - rect[0]) * (rect[3] - rect[1]) < 0.8 * cells:
            break                                   # otherwise the background is still there: allow bigger steps
    ends = tuple([before[0] < AROUND, before[1] < AROUND, after[0] < AROUND, after[1] < AROUND])   # the page itself ends there
    taken = {(x, y) for a, b, c, d in others
             for x in range(max(0, round((a - left) / cell)), min(width, round((c - left) / cell)))
             for y in range(max(0, round((b - top) / cell)), min(height, round((d - top) / cell)))}
    rect = _grow(rect, _connected(grid, width, height, rect), area, (width, height), ends, taken)
    return (max(0, left + rect[0] * cell), max(0, top + rect[1] * cell),
            min(page.width, left + rect[2] * cell), min(page.height, top + rect[3] * cell))


def _usual_colour(strip: Image.Image) -> tuple:
    """(share, colour): the most usual colour of a strip and how much of the strip has it."""
    pixels = list(zip(*(band.tobytes() for band in strip.split())))
    groups = Counter((r >> 4, g >> 4, b >> 4) for r, g, b in pixels)
    group = groups.most_common(1)[0][0]
    same = [c for c in pixels if (c[0] >> 4, c[1] >> 4, c[2] >> 4) == group]
    near = sum(n for g, n in groups.items() if all(abs(g[k] - group[k]) <= 1 for k in range(3)))
    return near / len(pixels), tuple(sum(c[n] for c in same) // len(same) for n in range(3))


def thumbnail(page: Image.Image, box: tuple, product: tuple | None) -> Image.Image:
    """A THUMB x THUMB picture: the product, padded with background when it is not square."""
    if product is None:
        rect = tuple(box)
    else:
        margin = 0.02 * max(product[2] - product[0], product[3] - product[1])
        rect = (max(0, product[0] - margin), max(0, product[1] - margin),
                min(page.width, product[2] + margin), min(page.height, product[3] + margin))
    part = page.crop(tuple(round(v) for v in rect))
    scale = THUMB / max(part.size)
    small = part.resize((max(1, round(part.width * scale)), max(1, round(part.height * scale))), Image.Resampling.LANCZOS)
    x, y = (THUMB - small.width) // 2, (THUMB - small.height) // 2
    wide, high = small.size
    first, second = [_usual_colour(small.crop(edge)) for edge in
                     (((0, 0, 2, high), (wide - 2, 0, wide, high)) if x else ((0, 0, wide, 2), (0, high - 2, wide, high)))]
    if min(first[0], second[0]) < 0.6:              # one side is mostly product: use the clearer side for both
        first = second = max(first, second)
    result = Image.new("RGB", (THUMB, THUMB), first[1])
    result.paste(second[1], (THUMB // 2, 0, THUMB, THUMB) if x else (0, THUMB // 2, THUMB, THUMB))
    result.paste(small, (x, y))
    return result
