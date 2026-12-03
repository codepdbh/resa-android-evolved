"""Render editable SVG sources, semantic profiles, atlas and design previews."""

import argparse
import functools
import io
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from resvg_py import svg_to_bytes

from control_design import ACTIONS, ICONS, LAYOUTS, THEMES


ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'assets'
CONTROLS = ASSETS / 'controls'
SIZES = (128, 256, 512)
VIEWPORTS = {
    '16x9': (960, 540), '18x9': (1080, 540), '19.5x9': (1170, 540),
    '20x9': (1200, 540), '16x10': (960, 600), '4x3': (960, 720),
}
THEME = THEMES['olive']
SHELL = (*bytes.fromhex(THEME['shell'][1:]), 216)
EDGE = (*bytes.fromhex(THEME['edge'][1:]), 175)


def write_text(relative, content):
    target = ASSETS / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding='utf-8', newline='\n')


def write_json(relative, content):
    write_text(relative, json.dumps(content, ensure_ascii=False, indent=2) + '\n')


def save(image, relative):
    target = ASSETS / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    image.save(target, optimize=True)


def render(source, size):
    data = svg_to_bytes(svg_path=str(source), width=size, height=size, skip_system_fonts=True)
    image = Image.open(io.BytesIO(data)).convert('RGBA')
    if image.size != (size, size) or not image.getbbox() or image.getchannel('A').getextrema() != (0, 255):
        raise ValueError(f'Recurso sin dimensiones o transparencia válidas: {source}')
    return image


def render_icons():
    definitions = {}
    images = {}
    for category, glyphs in ICONS.items():
        for name, glyph in glyphs.items():
            if name in definitions:
                raise ValueError(f'Icono duplicado: {name}')
            visual = 'octagon' if category in {'combat', 'car', 'plane', 'special_vehicles'} else 'circle'
            source = f'controls/source/svg/{category}/{name}.svg'
            if not (ASSETS / source).exists():
                write_text(source, '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128">\n'
                           '  <g fill="none" stroke="#FFFFFF" stroke-width="4.5" '
                           f'stroke-linecap="round" stroke-linejoin="round">\n    {glyph}\n  </g>\n</svg>\n')
            variants = {}
            for size in SIZES:
                image = render(ASSETS / source, size)
                variant = f'controls/png/{size}/{name}.png'
                save(image, variant)
                variants[str(size)] = variant
                if size == 128:
                    images[name] = image
            definitions[name] = dict(svg=source, png=variants, shape=visual)
            if category in {'joysticks', 'pedals', 'sliders', 'gauges'}:
                write_json(f'controls/{category}/{name}.json', dict(icon=name, shape=visual))
    return definitions, images


def generate_atlas(images):
    cell, margin, columns = 80, 4, 12
    rows = (len(images) + columns - 1) // columns
    atlas = Image.new('RGBA', (cell * columns, cell * rows))
    sprites = {}
    for index, (name, image) in enumerate(sorted(images.items())):
        x, y = index % columns * cell + margin, index // columns * cell + margin
        size = cell - 2 * margin
        atlas.alpha_composite(image.resize((size, size), Image.Resampling.LANCZOS), (x, y))
        sprites[name] = dict(x=x, y=y, width=size, height=size)
    save(atlas, 'controls/atlas/controls.png')
    write_json('controls/atlas/controls.json', dict(texture='controls/atlas/controls.png', size=list(atlas.size), sprites=sprites))


def generate_manifest(definitions):
    contexts = {action: [] for action in ACTIONS}
    for name, layout in LAYOUTS.items():
        write_json(f'controls/layouts/{name}.json', dict(version=1, id=name, reference_height=540, **layout))
        for item in layout['controls']:
            contexts[item['action']].append(name)
    for theme, values in THEMES.items():
        write_json(f'controls/themes/{theme}.json', values)
    actions = [{
        'id': name, 'label': action.label, 'icon': action.icon, 'contexts': contexts[name],
        'input_type': 'analog' if action.behavior in {'axis', 'delta'} else 'digital',
        'behavior': action.behavior, 'editable': True, 'mapping_status': 'engine_agnostic',
    } for name, action in ACTIONS.items()]
    write_json('controls/controls_manifest.json', dict(
        version=1, theme='olive', icons=definitions, controls=actions,
        contexts=list(LAYOUTS), atlas='controls/atlas/controls.json',
        repeat={'delay_ms': 350, 'interval_ms': 100},
    ))


def viewport(width, height):
    # Deliberately asymmetric to exercise the cutout side and the navigation edge.
    return (round(width * 0.052), round(height * 0.055), round(width * 0.97), round(height * 0.946))


def placement(item, safe, mirror=False):
    left, top, right, bottom = safe
    scale = min((bottom - top) / 540, (right - left) / 700)
    x_offset = item['x'] * scale
    x = left + x_offset if item['anchor'] == 'left' else right - x_offset
    if mirror:
        x = left + right - x
    y = top + item['y'] * scale
    width = item.get('width', item['hit']) * scale
    height = item.get('height', item['hit']) * scale
    return x, y, width, height, item['size'] * scale


def panel(image, x, y, size, icon, octagon=False, selected=False):
    draw = ImageDraw.Draw(image)
    r = size / 2
    rect = (x - r, y - r, x + r, y + r)
    if octagon:
        r2 = r * 0.49
        outline = [(x - r2, y - r), (x + r2, y - r), (x + r, y - r2), (x + r, y + r2),
                   (x + r2, y + r), (x - r2, y + r), (x - r, y + r2), (x - r, y - r2)]
        draw.polygon(outline, fill=SHELL, outline=EDGE, width=1)
    else:
        draw.ellipse(rect, fill=SHELL, outline=EDGE, width=2 if selected else 1)
    glyph = icon.resize((round(size), round(size)), Image.Resampling.LANCZOS)
    image.alpha_composite(glyph, (round(x - r), round(y - r)))


@functools.lru_cache(maxsize=8)
def typography(size):
    return ImageFont.truetype(ASSETS / 'fonts/Inter.ttf', size)


def landscape(width, height):
    image = Image.new('RGBA', (width, height), '#141A18')
    draw = ImageDraw.Draw(image)
    # The design fixture is authored geometry. It carries no game scenery.
    draw.rectangle((0, 0, width, height * 0.58), fill='#232E29')
    for row in range(1, 27):
        y = height * (0.33 + 0.66 * (row / 26) ** 2)
        draw.line((0, y, width, y), fill='#2B392F', width=1)
    for step in range(-10, 11):
        draw.line((width * 0.51, height * 0.31, width * (0.51 + 0.19 * step), height), fill='#2B392F')
    draw.line((width * 0.48, height * 0.78, width * 0.68, height * 0.40, width * 0.82, height * 0.52),
              fill='#39483B', width=2, joint='curve')
    return image


def preview(name, layout, aspect, size, definitions, images):
    width, height = size
    safe = viewport(width, height)
    base = landscape(width, height)
    draw = ImageDraw.Draw(base)
    draw.rounded_rectangle(safe, radius=14, outline='#688169', width=1)
    draw.rounded_rectangle((-17, height // 2 - 63, int(width * 0.038), height // 2 + 63),
                           radius=22, fill='#0B100E')
    x, y = safe[0] + 24, safe[1] + 15
    draw.text((x, y), layout['label'], fill='#ECF3EA', font=typography(26))
    draw.text((x, y + 36), f'Diseño táctil  /  {aspect.replace("x", ":")}  /  zona segura',
              fill='#B0BCAB', font=typography(14))
    overlay = Image.new('RGBA', size)
    surface = ImageDraw.Draw(overlay)
    for item in layout['controls']:
        cx, cy, hit_w, hit_h, diameter = placement(item, safe)
        action = ACTIONS[item['action']]
        glyph = action.icon
        if item['widget'] == 'camera':
            surface.rounded_rectangle((cx - hit_w / 2, cy - hit_h / 2, cx + hit_w / 2, cy + hit_h / 2),
                                      radius=18, outline='#4F6657')
            surface.text((cx, cy), 'Cámara', fill='#9BAFA2', font=typography(14), anchor='mm')
        else:
            panel(overlay, cx, cy, diameter, images[glyph], definitions[glyph]['shape'] == 'octagon',
                  selected=item['widget'] in {'stick', 'dynamic_stick'})
            if 'capability' in item:
                surface.ellipse((cx + diameter * .27, cy - diameter * .37, cx + diameter * .4, cy - diameter * .24),
                                fill=THEME['accent'])
    base.alpha_composite(overlay)
    output = f'controls/previews/{name}.png' if aspect == '16x9' else f'controls/previews/{aspect}/{name}.png'
    save(base.convert('RGB'), output)


def contact_sheet(definitions, images):
    width = 1200
    columns, cell_width, cell_height = 10, 113, 104
    rows = (len(images) + columns - 1) // columns
    base = Image.new('RGBA', (width, 101 + rows * cell_height), '#131816')
    draw = ImageDraw.Draw(base)
    draw.text((35, 22), 'Catálogo táctil', fill='#F1F5EE', font=typography(33))
    draw.text((37, 66), f'{len(images)} pictogramas originales', fill='#B7C4AA', font=typography(16))
    for index, (name, icon) in enumerate(sorted(images.items())):
        x, y = 35 + index % columns * cell_width + cell_width / 2, 133 + index // columns * cell_height
        panel(base, x, y, 58, icon, definitions[name]['shape'] == 'octagon')
        draw.text((x, y + 39), name.replace('_', ' '), fill='#B7C4AA', font=typography(12), anchor='mt')
    save(base.convert('RGB'), 'controls/previews/contact_sheet.png')


def brand():
    source = 'branding/touch_lab.svg'
    if not (ASSETS / source).exists():
        write_text(source, '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128">\n'
                   '  <rect x="8" y="8" width="112" height="112" rx="28" fill="#1B201C"/>\n'
                   '  <path d="M31 79V49l18-18h30l18 18v30L79 97H49Z" fill="none" stroke="#A2AE78" stroke-width="5"/>\n'
                   '  <circle cx="64" cy="64" r="15" fill="none" stroke="#F1F5EE" stroke-width="6"/>\n'
                   '  <path d="M64 27v12m0 50v12M27 64h12m50 0h12" stroke="#83AC5F" stroke-width="6" stroke-linecap="round"/>\n'
                   '</svg>\n')
    save(render(ASSETS / source, 128), 'icons/touch_lab.png')
    save(landscape(960, 540).convert('RGB'), 'launcher/landscape.png')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--skip-previews', action='store_true')
    args = parser.parse_args()
    definitions, images = render_icons()
    generate_manifest(definitions)
    generate_atlas(images)
    brand()
    if not args.skip_previews:
        for name, layout in LAYOUTS.items():
            for aspect, size in VIEWPORTS.items():
                preview(name, layout, aspect, size, definitions, images)
        contact_sheet(definitions, images)
    print(f'{len(definitions)} SVG, {len(definitions) * len(SIZES)} PNG, {len(ACTIONS)} acciones, {len(LAYOUTS)} perfiles')


if __name__ == '__main__':
    main()
