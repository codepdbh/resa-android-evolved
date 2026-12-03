"""Validate the generated asset contract and every possible hitbox in each profile."""

import itertools
import json
import re
import xml.etree.ElementTree as ET

from PIL import Image, ImageChops

from generate_control_assets import ASSETS, CONTROLS, SIZES, VIEWPORTS, placement, viewport


def load(relative):
    return json.loads((ASSETS / relative).read_text(encoding='utf-8'))


def require(condition, explanation):
    if not condition:
        raise ValueError(explanation)


def identifier(value):
    return re.fullmatch('[a-z][a-z0-9_]*', value) is not None


def overlaps(a, b):
    ax, ay, aw, ah, _ = a
    bx, by, bw, bh, _ = b
    return abs(ax - bx) < (aw + bw) / 2 and abs(ay - by) < (ah + bh) / 2


def main():
    manifest = load('controls/controls_manifest.json')
    require(manifest['version'] == 1, 'Versión de manifiesto incompatible')
    actions = {entry['id']: entry for entry in manifest['controls']}
    icons = manifest['icons']
    contexts = manifest['contexts']
    require(len(actions) == len(manifest['controls']), 'Acciones duplicadas')
    require(len(contexts) == len(set(contexts)), 'Perfiles duplicados')
    require(all(map(identifier, {*actions, *icons, *contexts})), 'Identificador inválido')
    rendered = {size: set() for size in SIZES}
    atlas_sources = {}
    for name, icon in icons.items():
        file = ASSETS / icon['svg']
        svg = ET.parse(file).getroot()
        require(svg.tag.endswith('}svg') and svg.get('viewBox') == '0 0 128 128' and len(svg), str(file))
        require(file.stem == name and icon['shape'] in {'circle', 'octagon'}, name)
        for size in SIZES:
            variant = ASSETS / icon['png'][str(size)]
            require(variant == CONTROLS / 'png' / str(size) / f'{name}.png', f'Ruta inesperada: {variant}')
            with Image.open(variant) as image:
                image.load()
                require(image.mode == 'RGBA' and image.size == (size, size), str(variant))
                alpha = image.getchannel('A')
                require(alpha.getextrema() == (0, 255), f'Canal alfa inválido: {variant}')
                x1, y1, x2, y2 = alpha.getbbox()
                require(min(x1, y1, size - x2, size - y2) >= size * 0.08, f'Margen insuficiente: {variant}')
                if size == 128:
                    atlas_sources[name] = image.copy()
            rendered[size].add(variant)
    for size in SIZES:
        require(rendered[size] == set((CONTROLS / 'png' / str(size)).glob('*.png')), 'PNG huérfanos')

    atlas_spec = load(manifest['atlas'])
    require(set(atlas_spec['sprites']) == set(icons), 'Cobertura del atlas')
    with Image.open(ASSETS / atlas_spec['texture']) as atlas:
        require(list(atlas.size) == atlas_spec['size'] and atlas.mode == 'RGBA', 'Textura del atlas')
        for name, rect in atlas_spec['sprites'].items():
            x, y, width, height = (rect[key] for key in ('x', 'y', 'width', 'height'))
            require(0 <= x < x + width <= atlas.width and 0 <= y < y + height <= atlas.height, name)
            expected = atlas_sources[name].resize((width, height), Image.Resampling.LANCZOS)
            actual = atlas.crop((x, y, x + width, y + height))
            require(not ImageChops.difference(expected, actual).getbbox(), f'Sprite distinto: {name}')
    atlas_regions = [(name, (r['x'] + r['width']/2, r['y'] + r['height']/2, r['width'], r['height'], 0))
                     for name, r in atlas_spec['sprites'].items()]
    for (name, a), (other, b) in itertools.combinations(atlas_regions, 2):
        require(not overlaps(a, b), f'Atlas: {name} y {other}')

    actual_contexts = {action: [] for action in actions}
    for name in contexts:
        layout = load(f'controls/layouts/{name}.json')
        require(layout['id'] == name and layout['reference_height'] == 540, name)
        seen = set()
        for control in layout['controls']:
            action = control['action']
            require(action in actions and action not in seen, f'{name}: {action}')
            require(control['anchor'] in {'left', 'right'} and 0 < control['size'] <= control['hit'], action)
            require('capability' not in control or identifier(control['capability']), action)
            behavior = actions[action]['behavior']
            expected = {'stick': 'axis', 'dynamic_stick': 'axis', 'dpad': 'axis', 'slider': 'axis', 'camera': 'delta'}
            widget = control['widget']
            require((widget == 'button' and behavior in {'press', 'hold', 'release', 'repeat'}) or
                    (widget in expected and behavior == expected[widget]), f'Entrada incompatible: {action}')
            seen.add(action)
            actual_contexts[action].append(name)
        safe_areas = {aspect: viewport(*size) for aspect, size in VIEWPORTS.items()}
        safe_areas.update({'compact': (0, 0, 700, 540), 'compact_portrait': (0, 0, 320, 550)})
        for aspect, safe in safe_areas.items():
            for mirror in (False, True):
                hitboxes = [(c['action'], placement(c, safe, mirror)) for c in layout['controls']]
                for action, (x, y, w, h, _) in hitboxes:
                    require(safe[0] <= x-w/2 and x+w/2 <= safe[2] and safe[1] <= y-h/2 and y+h/2 <= safe[3],
                            f'{name}/{aspect}: {action} sale del área segura')
                for (action, a), (other, b) in itertools.combinations(hitboxes, 2):
                    require(not overlaps(a, b), f'{name}/{aspect}: {action} solapa {other}')
            if aspect in VIEWPORTS:
                part = '' if aspect == '16x9' else f'{aspect}/'
                with Image.open(CONTROLS / 'previews' / part / f'{name}.png') as image:
                    require(image.size == VIEWPORTS[aspect], f'Preview inválido: {name}/{aspect}')
                    image.verify()
    for action, spec in actions.items():
        require(spec['icon'] in icons and spec['contexts'] == actual_contexts[action], action)
        require(spec['input_type'] == ('analog' if spec['behavior'] in {'axis', 'delta'} else 'digital'), action)
    print(f'{len(icons)} iconos y atlas verificados; {len(contexts) * 16} casos de hitboxes y '
          f'{len(contexts) * len(VIEWPORTS)} previews verificados')


if __name__ == '__main__':
    main()
