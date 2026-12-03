"""Generate the touch action inventory and asset catalog from the manifest."""

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / 'docs'
CONTROLS = ROOT / 'assets/controls'


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def save(name, lines):
    (DOCS / name).write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='\n')


def main():
    manifest = load(CONTROLS / 'controls_manifest.json')
    contexts = manifest['contexts']
    icons = manifest['icons']
    actions = manifest['controls']
    requirements = {a['id']: set() for a in actions}
    for context in contexts:
        for slot in load(CONTROLS / 'layouts' / f'{context}.json')['controls']:
            if 'capability' in slot:
                requirements[slot['action']].add(f"{context} · {slot['capability']}")

    lines = [
        '# Auditoría de entrada táctil', '',
        'El inventario define acciones para un kit de entrada genérico. Los identificadores son parte del contrato de '
        'Touch Lab. Las capacidades pertenecen a la aplicación que aloja los perfiles.', '',
        'Android entrega los IDs de puntero a `TouchSurface.onTouchEvent`. `TouchInput` captura cada ID de forma '
        'independiente. El host recibe pulsos, estado de captura, ejes o desplazamiento. Un cambio de perfil, la '
        'pérdida de foco o `ACTION_CANCEL` libera todo el estado.', '',
        '| Comportamiento | Entrada | Momento de activación | Función |',
        '| --- | --- | --- | --- |',
        '| `press` | Digital | Contacto inicial, un pulso | `Input::down` |',
        '| `hold` | Digital | Un pulso inicial y un estado mantenido hasta la liberación o cancelación | `Input::down`, `Input::sample` |',
        '| `release` | Digital | Al levantar un puntero capturado, un pulso | `Input::up` |',
        '| `repeat` | Digital | Contacto inicial, espera de 350 ms e intervalo de 100 ms | `Input::down`, `Input::sample` |',
        '| `axis` | Analógica | Captura y desplazamiento, con zona muerta en los sticks | `Input::set_position` |',
        '| `delta` | Analógica | Diferencia entre posiciones de un puntero capturado | `Input::set_position` |',
        '', '## Inventario', '',
        '| Identificador | Acción | Entrada | Icono | Perfiles | Condiciones adicionales |',
        '| --- | --- | --- | --- | --- | --- |',
    ]
    for entry in actions:
        name = entry['id']
        profiles = ', '.join(entry['contexts']) or 'Disponible para composición'
        conditions = ', '.join(sorted(requirements[name])) or 'Perfil activo'
        lines.append(f'| `{name}` | {entry["label"]} | `{entry["behavior"]}` | `{entry["icon"]}` | {profiles} | {conditions} |')
    lines += ['', 'El guardado está condicionado a `save_available`. Las acciones con capacidades requieren que el host '
              'las habilite. El laboratorio publica eventos semánticos para estas acciones.', '',
              '[Gestos multitáctiles de Android](https://developer.android.com/develop/ui/views/touch-and-input/gestures/multi)']
    save('INPUT_SYSTEM_AUDIT.md', lines)

    lines = ['# Catálogo de assets táctiles', '',
             f'El paquete tiene {len(icons)} SVG editables, {len(icons) * 3} PNG con canal alfa, {len(actions)} acciones '
             f'y {len(contexts)} perfiles. Los PNG usan el mismo espacio de 128 unidades que su SVG.', '',
             '[Hoja de contacto](../assets/controls/previews/contact_sheet.png) · '
             '[Manifiesto](../assets/controls/controls_manifest.json) · [Atlas](../assets/controls/atlas/controls.png)', '',
             '| Icono | SVG | PNG | Silueta del tema |', '| --- | --- | --- | --- |']
    for name, icon in sorted(icons.items()):
        png = ' · '.join(f'[{size}](../assets/{path})' for size, path in icon['png'].items())
        lines.append(f'| `{name}` | [SVG](../assets/{icon["svg"]}) | {png} | `{icon["shape"]}` |')
    save('CONTROL_ASSET_CATALOG.md', lines)


if __name__ == '__main__':
    main()
