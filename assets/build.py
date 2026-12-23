"""Builds the README panels from the content and design of sanchezarisa.com.

    pip install uharfbuzz
    python assets/build.py <path to the website repository> <path to Archivo[wdth,wght].ttf>

GitHub strips styles and web fonts from a README, so the text is drawn as outlines.
Font: https://github.com/google/fonts/tree/main/ofl/archivo (OFL)
"""

import re
import sys
from html import escape
from pathlib import Path

import uharfbuzz as hb

SITE, FONT = Path(sys.argv[1]), sys.argv[2]
OUT = Path(__file__).parent

SLATE, DARK, RAISED = "#282c34", "#212529", "#343a40"
CORAL, BLUSH, MAROON = "#f56565", "#fed7d7", "#822727"
MIST, INK, WHITE = "#cbd5e0", "#1a202c", "#fff"


# ---------- Content, read from the website ----------

def source(path):
    return (SITE / path).read_text(encoding="utf-8")


def find(pattern, text):
    match = re.search(pattern, text, re.S)
    if not match:
        sys.exit(f"Not found in the website: {pattern}")
    return match.group(1)


def strings(text):
    return re.findall(r"'([^']*)'", text)


en, profile, system = source("src/i18n/en.ts"), source("src/data/profile.ts"), source("src/components/SystemMap.astro")
en = en[en.index("export const en"):]
hero = find(r"\n  hero: \{(.*?)\n  \},", en)
labels = dict(re.findall(r"(\w+): '([^']*)'", find(r"\n  map: \{(.*?)\n  \},", en)))
headings = dict(re.findall(r"(\w+): '([^']*)'", find(r"\n  stack: \{(.*?)\n  \},", en)))
contact = dict(re.findall(r"(\w+): '([^']*)'", find(r"\n  contact: \{(.*?)\n  \},", en)))
stack = {key: strings(items) for key, items in
         re.findall(r"(\w+): \[(.*?)\]", find(r"const stack = \{(.*?)\n\} as const", profile), re.S)}
icons = {name.strip("'"): path for name, path in
         re.findall(r"^  ('[^']+'|\w+):\s*'([^']+)'", source("src/data/tech-icons.ts"), re.M)}
nodes = re.findall(r"\{ x: (\d+), y: (\d+), w: (\d+), label: labels\.(\w+), tech: '([^']*)'(, main: true)? \}", system)
wires = re.findall(r"\{ d: '([^']+)', at: ([\d.]+) \}", system)

NAME = find(r"name: '([^']*)'", profile)
EMAIL = find(r"email: '([^']*)'", profile)
ROLE = find(r"role: '([^']*)'", hero)
LEAD = find(r"lead: '([^']*)'", hero)
PHRASES = strings(find(r"phrases: \[(.*?)\]", hero))


# ---------- Drawing ----------

face = hb.Face(hb.Blob.from_file_path(FONT))
fonts = {}


def shape(text, size, weight=400, width=100, spacing=0.0):
    """Returns the outline of a line of text, starting at 0,0, and its width."""
    if (weight, width) not in fonts:
        fonts[weight, width] = hb.Font(face)
        fonts[weight, width].set_variations({"wght": weight, "wdth": width})
    font = fonts[weight, width]
    buffer = hb.Buffer()
    buffer.add_str(text)
    buffer.guess_segment_properties()
    hb.shape(font, buffer)
    scale, x, path = size / face.upem, 0.0, []
    for glyph, position in zip(buffer.glyph_infos, buffer.glyph_positions):
        dx, dy = x + position.x_offset * scale, position.y_offset * scale

        def point(*values):
            return " ".join(f"{dx + v * scale:.1f}" if i % 2 == 0 else f"{-dy - v * scale:.1f}"
                            for i, v in enumerate(values))

        funcs = hb.DrawFuncs()
        funcs.set_move_to_func(lambda a, b, _: path.append("M" + point(a, b)))
        funcs.set_line_to_func(lambda a, b, _: path.append("L" + point(a, b)))
        funcs.set_quadratic_to_func(lambda a, b, c, d, _: path.append("Q" + point(a, b, c, d)))
        funcs.set_cubic_to_func(lambda a, b, c, d, e, f, _: path.append("C" + point(a, b, c, d, e, f)))
        funcs.set_close_path_func(lambda _: path.append("Z"))
        font.draw_glyph(glyph.codepoint, funcs)
        x += position.x_advance * scale + spacing * size
    return "".join(path), x - spacing * size


def text(content, x, y, size, fill, weight=400, width=100, spacing=0.0):
    path, _ = shape(content, size, weight, width, spacing)
    return f'<path transform="translate({x:.1f} {y:.1f})" fill="{fill}" d="{path}"/>'


def paragraph(content, x, y, size, fill, limit, leading=1.5):
    """Wraps the text at `limit` and returns its lines and the last baseline."""
    lines, line = [], ""
    for word in content.split():
        candidate = f"{line} {word}".strip()
        if line and shape(candidate, size)[1] > limit:
            lines.append(line)
            candidate = word
        line = candidate
    lines.append(line)
    drawn = [text(item, x, y + i * size * leading, size, fill) for i, item in enumerate(lines)]
    return "".join(drawn), y + (len(lines) - 1) * size * leading


def save(name, width, height, body, title, background, style=""):
    style = f"<style>{style}</style>" if style else ""
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height:.0f}" role="img">'
           f'<title>{escape(title)}</title>{style}'
           f'<rect width="{width}" height="{height:.0f}" rx="24" fill="{background}"/>{body}</svg>\n')
    (OUT / name).write_text(svg, encoding="utf-8", newline="\n")
    print(f"{name}: {width}x{height:.0f}, {len(svg) // 1024} KB")


# ---------- Parts ----------

def draw_name(x, y, size):
    parts = []
    for i, word in enumerate(NAME.split()):
        baseline = y + i * size
        _, width = shape(word, size, 750, 118, -0.02)
        parts.append(f'<rect x="{x - 0.06 * size:.1f}" y="{baseline - 0.17 * size:.1f}" '
                     f'width="{width + 0.12 * size:.1f}" height="{0.26 * size:.1f}" fill="{CORAL}"/>')
        parts.append(text(word, x, baseline, size, WHITE, 750, 118, -0.02))
    return "".join(parts)


def draw_role(x, y, size):
    """The subtitle: types each phrase once and ends on the job title, which is what shows without animation."""
    title, title_width = shape(ROLE, size, 600, 105, -0.005)
    pad, height = 0.7 * size, 1.9 * size
    width, baseline = title_width + 2 * pad, 1.27 * size
    code = min(size * 0.92, title_width / (0.6 * max(map(len, PHRASES))))

    events, clock = [], 2.5  # (time, cover position, steps until the next event)
    visible, current, current_width, current_length = [], None, title_width, len(ROLE)
    starts = 0.0
    for phrase in [*PHRASES, None]:
        events.append((clock, current_width, current_length))
        clock += current_length * 0.025
        events.append((clock, 0, 0))
        visible.append((current, starts, clock))
        starts, current = clock, phrase
        current_length = len(phrase or ROLE)
        current_width = code * 0.6 * len(phrase) if phrase else title_width
        events.append((clock + 0.01, 0, current_length))
        clock += current_length * 0.06
        events.append((clock, current_width, 0))
        if phrase:
            clock += 1.5
    visible.append((None, starts, clock))
    total = clock

    def at(seconds):
        return f"{seconds / total * 100:.3f}%"

    frames = f"0%{{transform:translateX({title_width:.1f}px)}}"
    for time, position, steps in events:
        timing = f"steps({steps})" if steps else "step-end"
        frames += f"{at(time)}{{transform:translateX({position:.1f}px);animation-timing-function:{timing}}}"
    css = f"@keyframes type{{{frames}}}"
    run = f"{total:.2f}s step-end both"
    css += "@keyframes title{" + f"0%{{opacity:1}}{at(visible[0][2])}{{opacity:0}}{at(visible[-1][1])},100%{{opacity:1}}" + "}"
    css += "@keyframes caret{0%{opacity:1}100%{opacity:0}}"

    phrases = ""
    for i, (phrase, start, end) in enumerate(visible[1:-1]):
        css += f"@keyframes p{i}{{0%{{opacity:0}}{at(start)}{{opacity:1}}{at(end)},100%{{opacity:0}}}}"
        phrases += (f'<text class="phrase" style="animation:p{i} {run}" x="{pad:.1f}" y="{baseline:.1f}" '
                    f'font-size="{code:.2f}" textLength="{code * 0.6 * len(phrase):.1f}">{escape(phrase)}</text>')
    css += (f".phrase{{opacity:0;fill:{MAROON};font-family:ui-monospace,'Cascadia Mono',Consolas,Menlo,monospace}}"
            f".title{{animation:title {run}}}.cover{{animation:type {total:.2f}s both}}"
            f".caret{{opacity:0;animation:caret {run}}}"
            "@media (prefers-reduced-motion:reduce){.title,.cover,.caret,.phrase{animation:none!important}}")

    body = (f'<g transform="translate({x} {y})">'
            f'<clipPath id="pill"><rect width="{width:.1f}" height="{height:.1f}" rx="16"/></clipPath>'
            f'<g clip-path="url(#pill)"><rect width="{width:.1f}" height="{height:.1f}" fill="{BLUSH}"/>'
            f'<path class="title" transform="translate({pad:.1f} {baseline:.1f})" fill="{MAROON}" d="{title}"/>{phrases}'
            f'<g transform="translate({pad:.1f} 0)"><g class="cover" style="transform:translateX({title_width:.1f}px)">'
            f'<rect x="1" width="{width:.1f}" height="{height:.1f}" fill="{BLUSH}"/>'
            f'<rect class="caret" x="1" y="{0.45 * size:.1f}" width="2" height="{size:.1f}" fill="{MAROON}"/>'
            f'</g></g></g></g>')
    return body, css, height


def draw_map(x, y):
    parts = []
    for path, start in wires:
        parts.append(f'<path class="wire" d="{path}"/><path class="pulse" d="{path}" pathLength="100" style="animation-delay:{start}s"/>')
    for left, top, width, label, tech, main in nodes:
        left, top = int(left), int(top)
        parts.append(f'<rect x="{left}" y="{top}" width="{width}" height="80" rx="14" fill="{CORAL if main else RAISED}"/>')
        parts.append(text(labels[label], left + 15, top + 34, 21, INK if main else WHITE, 650))
        parts.append(text(tech, left + 15, top + 59, 19, INK if main else MIST))
    css = (f".wire,.pulse{{fill:none;stroke-width:3}}.wire{{stroke:{MIST};stroke-opacity:.35}}"
           f".pulse{{stroke:{CORAL};stroke-width:5;stroke-dasharray:22 300;stroke-dashoffset:22;animation:travel 6.4s linear infinite}}"
           "@keyframes travel{0%{stroke-dashoffset:22}14%,100%{stroke-dashoffset:-101}}"
           "@media (prefers-reduced-motion:reduce){.pulse{display:none}}")
    return f'<g transform="translate({x} {y})">{"".join(parts)}</g>', css


# ---------- Panels ----------

def build_hero():
    role, role_css, _ = draw_role(64, 372, 28)
    lead, _ = paragraph(LEAD, 64, 472, 23, MIST, 500)
    diagram, map_css = draw_map(636, 54)
    save("hero.svg", 1200, 608, draw_name(64, 136, 92) + role + lead + diagram, f"{NAME}, {ROLE}", SLATE, role_css + map_css)

    role, role_css, _ = draw_role(36, 314, 26)
    lead, end = paragraph(LEAD, 36, 408, 23, MIST, 408)
    save("hero-mobile.svg", 480, end + 40, draw_name(36, 104, 80) + role + lead, f"{NAME}, {ROLE}", SLATE, role_css)


def build_stack(name, width, margin, label_width, size):
    parts, y = [], margin
    for key, items in stack.items():
        also = key == "also"
        font = (size * 0.72, 400, 100) if also else (size, 600, 108)
        fill, line = (MIST if also else WHITE), font[0] * (1.7 if also else 1.5)
        left = margin + label_width
        parts.append(text(headings[key], margin, y + size * 0.75, size * 0.68, MIST))
        if not label_width:
            y += size * 1.35
        x, baseline = left, y + size * 0.8
        for item in items:
            icon = None if also else icons.get(item)
            indent = font[0] * 1.35 if icon else 0
            item_width = indent + shape(item, *font)[1]
            if x > left and x + item_width > width - margin:
                x, baseline = left, baseline + line
            if icon:
                parts.append(f'<path transform="translate({x:.1f} {baseline - font[0] * 0.85:.1f}) scale({font[0] / 24:.3f})" fill="{MIST}" d="{icon}"/>')
            parts.append(text(item, x + indent, baseline, font[0], fill, *font[1:]))
            x += item_width + font[0] * 1.1
        y = baseline + size * 1.3
    save(name, width, y - size * 1.3 + margin * 0.85, "".join(parts), headings["title"], DARK)


def build_contact(name, width, margin, title_size, email_size):
    y = margin + title_size * 0.75
    title = text(contact["title"], margin, y, title_size, WHITE, 750, 118, -0.02)
    body, y = paragraph(contact["text"], margin, y + title_size * 0.6 + 26, 22, MIST, min(width - 2 * margin, 560))
    y += email_size + 38
    email_width = shape(EMAIL, email_size, 750, 112, -0.02)[1]
    line = f'<rect x="{margin}" y="{y + email_size * 0.25:.1f}" width="{email_width:.1f}" height="{email_size * 0.1:.1f}" fill="{CORAL}"/>'
    email = text(EMAIL, margin, y, email_size, WHITE, 750, 112, -0.02)
    save(name, width, y + margin, title + body + line + email, f'{contact["title"]}: {EMAIL}', RAISED)


def build_button(name, label, fill):
    path, width = shape(label, 19, 700)
    total = width + 52
    (OUT / name).write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{total:.0f}" height="48" viewBox="0 0 {total:.1f} 48" role="img">'
        f'<title>{escape(label)}</title><rect width="{total:.1f}" height="48" rx="24" fill="{fill}"/>'
        f'<path transform="translate(26 30.5)" fill="{WHITE}" d="{path}"/></svg>\n', encoding="utf-8", newline="\n")
    print(f"{name}: {total:.0f}x48")


build_hero()
build_stack("stack.svg", 1200, 56, 240, 26)
build_stack("stack-mobile.svg", 480, 32, 0, 26)
build_contact("contact.svg", 1200, 72, 46, 46)
build_contact("contact-mobile.svg", 480, 32, 34, 30)
build_button("button-website.svg", "sanchezarisa.com", CORAL)
build_button("button-email.svg", find(r"primary: '([^']*)'", hero), RAISED)
build_button("button-linkedin.svg", "LinkedIn", RAISED)
