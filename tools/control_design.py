"""Original semantic controls and authored SVG geometry."""

from dataclasses import dataclass


def path(data):
    return f'<path d="{data}"/>'


def circle(x, y, radius):
    return f'<circle cx="{x}" cy="{y}" r="{radius}"/>'


def rotate(glyph, degrees):
    return f'<g transform="rotate({degrees} 64 64)">{glyph}</g>'


ARROW = path('M64 87V41m-16 17 16-17 16 17')
CHEVRON = path('m46 70 18-18 18 18')
WAVE = path('M38 76q8-8 17 0t17 0 18 0')
AXES = path('M64 38v52M38 64h52M58 44l6-6 6 6m-6 46-6-6m6 6 6-6M44 58l-6 6 6 6m40-12 6 6-6 6')
CAMERA = path('M40 51h12l5-7h14l5 7h12v32H40z') + circle(64, 66, 9)
TARGET = circle(64, 64, 15) + path('M64 39v13m0 24v13M39 64h13m24 0h13')
PERSON = circle(66, 43, 6) + path('m63 53-8 16-12 13m12-13 20 4 8 12m-22-28 13 3 9-9')
DOOR = path('M64 42h19v44H64M39 64h31M57 52l13 12-13 12')
PEDAL = path('M56 41h20l-4 34-12 12H49zm2 10h10m-12 10h11m-13 10h10')
FLIGHT = path('m40 64 14-4 5-19h10l5 19 14 4v8H73l-4 12H59l-4-12H40z')
SWIM = circle(75, 53, 6) + path('m43 66 14-13 12 10 15 2') + WAVE
HAND = path('M49 65V53q0-6 7-5v12-17q0-6 7-6v21-17q7-4 7 3v15-11q7-4 7 3v15l5-2q6 2 3 8L73 85H56L44 69q-2-7 5-4z')
HOOK = path('M55 42h18M64 42v26q11 0 11 9a11 11 0 0 1-22 0')
GEAR = path('m60 39 8 0 3 9 7 4 9-2 4 7-6 7v8l6 6-4 7-9-2-7 4-3 7h-8l-3-7-7-4-9 2-4-7 6-6v-8l-6-7 4-7 9 2 7-4z') + circle(64, 66, 8)


# All geometry uses the same 128-unit canvas and stroke family.
ICONS = {
    'common': {
        'pause': path('M56 45v38m16-38v38'),
        'resume': path('m55 44 26 20-26 20z'),
        'map': path('m41 51 15-8 16 7 15-7v36l-15 8-16-7-15 7zm15-8v37m16-30v37'),
        'settings': GEAR,
        'save': path('M43 43h35l7 7v35H43zm10 0v17h20V43M53 85V69h22v16'),
        'back': path('M84 64H44m15-15L44 64l15 15'),
        'confirm': path('m43 65 13 13 28-29'),
        'cancel': path('m48 48 32 32m0-32L48 80'),
        'camera': CAMERA,
        'camera_reset': path('M82 53a20 20 0 1 0 2 20M82 42v13H69') + circle(64, 65, 4),
        'look_back': path('M86 79V65a15 15 0 0 0-15-15H43m12-12L43 50l12 12'),
        'dpad': path('M56 40h16v16h16v16H72v16H56V72H40V56h16z'),
        'move_stick': AXES,
        'camera_stick': path('M38 53v-12h14m24 0h14v12m0 22v12H76m-24 0H38V75') + circle(64, 64, 10),
        'slider': path('M40 73h48M47 54h34') + circle(60, 73, 7) + circle(72, 54, 6),
        'up': CHEVRON,
        'down': rotate(CHEVRON, 180),
        'left': rotate(CHEVRON, -90),
        'right': rotate(CHEVRON, 90),
        'zoom_in': circle(58, 58, 15) + path('m69 69 15 15M51 58h14m-7-7v14'),
        'zoom_out': circle(58, 58, 15) + path('m69 69 15 15M51 58h14'),
    },
    'on_foot': {
        'walk': PERSON,
        'sprint': PERSON + path('M39 53h10m-12 10h9'),
        'jump': path('M43 81h42M64 70V41m-12 12 12-12 12 12'),
        'climb': path('M43 43v42m22-42v42M43 52h22m-22 12h22m-22 12h22m15 7V49m-6 7 6-7 6 7'),
        'crouch': circle(75, 52, 6) + path('m69 59-18 9 18 4 8 12H55l-10-8 6-8m15-6 14 5'),
        'enter_vehicle': DOOR,
        'exit_vehicle': path('M59 42H44v44h15m-3-22h33M76 52l13 12-13 12'),
    },
    'combat': {
        'fire': path('m64 39 5 12 13-5-4 13 12 5-12 5 4 13-13-5-5 12-5-12-13 5 4-13-12-5 12-5-4-13 13 5z'),
        'aim': TARGET,
        'target_lock': circle(64, 64, 9) + path('M40 54V40h14m20 0h14v14m0 20v14H74m-20 0H40V74'),
        'target_next': circle(56, 64, 12) + path('M56 47v6m0 22v6m23-27 10 10-10 10'),
        'target_previous': circle(72, 64, 12) + path('M72 47v6m0 22v6M49 54 39 64l10 10'),
        'melee': path('m44 69 13-15 7 3 5-7 8 4 7 10-8 15-13 5-14-5zm15-13 4 9m8-12 4 9m-24 2 9 8'),
        'block': path('m64 41 20 8v16q0 14-20 23-20-9-20-23V49z'),
        'attack_alt': path('m70 38-25 30h16l-4 22 27-34H67z'),
        'weapon_next': path('M39 72h36m-29-9h20l7-8h15v-8H55l-9 16m29 3 9 6-9 8'),
        'weapon_previous': path('M53 72h36m-43-9h20l7-8h15v-8H55l-9 16m7 3-9 6 9 8'),
        'reload': path('M82 56a20 20 0 1 0-2 21m2-34v14H69m-10 1h10v18H59z'),
        'throw': path('M42 83q1-31 36-32m-9-6 9 6-7 9') + circle(84, 46, 5),
        'photo': CAMERA + path('M50 75h5m25-17h2'),
    },
    'car': {
        'steering_wheel': circle(64, 64, 24) + circle(64, 64, 7) + path('M43 54l15 7m12 0 15-7M64 71v16'),
        'accelerate': PEDAL + path('M79 59V47m-5 5 5-5 5 5'),
        'brake': PEDAL + path('M76 78h12m-6-6v12'),
        'reverse': path('M85 76H59a12 12 0 0 1 0-24h13M65 45l8 7-8 8'),
        'handbrake': circle(64, 64, 16) + path('M43 45q-15 19 0 38m42-38q15 19 0 38m-26-11V56h7a5 5 0 0 1 0 10h-7'),
        'horn': path('M43 67v-9h12l16-12v36L55 68H43zm35-16q11 13 0 26m6-32q17 19 0 38'),
        'radio_next': path('M42 55h29v24H42zm2-1 19-14m-12 25h10m-10 6h10m16-13 11 9-11 9'),
        'radio_previous': path('M57 55h29v24H57zm2-1 19-14m-12 25h10m-10 6h10m-25-13-11 9 11 9'),
        'nitro': path('M61 51h13l8 8-18 25H50l-5-9zm7 1 6-10 8 5-5 9M60 64h10m-14 8h10'),
        'hydraulics': path('M43 72h42m-37-1v11m32-11v11M47 61l6-10h22l6 10v10H47zm17-13V39m-6 5 6-6 6 6'),
        'submission': path('M54 87V42h31l-8 10 8 10H54'),
    },
    'motorcycle': {
        'lean_forward': path('m45 72 15-19 20-1m-12-7 12 7-11 8m-16 9 11 9H45') + circle(48, 78, 7) + circle(80, 78, 7),
        'lean_back': path('m83 72-15-19-20-1m12-7-12 7 11 8m16 9-11 9h19') + circle(48, 78, 7) + circle(80, 78, 7),
        'wheelie': path('m47 76 11-21 21-9m-21 9 9 15m-14-3 14 3') + circle(47, 78, 8) + circle(81, 48, 8),
        'stoppie': path('m47 47 11 21 21 9m-21-9 9-15m-14 3 14-3') + circle(47, 45, 8) + circle(81, 75, 8),
    },
    'bicycle': {
        'pedal': circle(46, 72, 10) + circle(82, 72, 10) + path('m46 72 10-20 11 20H46m21 0 9-24h7m-1 24-6-24M51 52h11'),
        'pedal_fast': path('M42 49h18m-23 9h14m25-12 12 17-13 17H49l13-17-7-10m17 9h16'),
        'bmx_jump': path('M64 60V39m-8 8 8-8 8 8m-26 39 11-17 11 17H46m22 0 8-20h7m-1 20-6-20') + circle(46, 86, 6) + circle(82, 86, 6),
    },
    'boat': {
        'boat_throttle': path('M40 68h48l-9 11H51zm14-1V48l21 19M39 86q7-5 14 0t14 0 14 0m0-37h8m-4-4v8'),
    },
    'plane': {
        'flight_stick': FLIGHT,
        'pitch_up': path('M39 72h46M43 65l34-18m-11-1 11 1-4 11'),
        'pitch_down': rotate(path('M39 72h46M43 65l34-18m-11-1 11 1-4 11'), 180),
        'roll_left': path('M43 47a23 23 0 0 1 39 7m-40-17v11h11m-11 23 44-9'),
        'roll_right': path('M85 47a23 23 0 0 0-39 7m40-17v11H75m11 23-44-9'),
        'yaw_left': path('m55 44-13 13 13 13m-13-13h32a12 12 0 0 1 0 24h-8'),
        'yaw_right': path('m73 44 13 13-13 13m13-13H54a12 12 0 0 0 0 24h8'),
        'throttle_up': path('M43 84h12V71h13V58h17M78 46v15m-7-8h14'),
        'throttle_down': path('M43 56h12v13h13v13h17m-14-31h14'),
        'air_brake': path('M42 65h44m-33 0-6-17h34l-6 17m-25 8-7 10m35-10 7 10'),
        'landing_gear': path('M40 48h48m-24 0v20m-14 0h28') + circle(50, 75, 7) + circle(78, 75, 7),
        'vtol': path('M41 49h46M58 49v20m12-20v20m-18-5 6 6 6-6m0 0 6 6 6-6M49 80h30'),
        'nozzle_up': path('M49 83h30L73 69H55zm15-18V42m-9 9 9-9 9 9'),
        'nozzle_down': path('M49 45h30L73 59H55zm15 18v23m-9-9 9 9 9-9'),
    },
    'helicopter': {
        'heli_stick': path('M40 48h48m-24 0v8m-18 12 4-12h20l8 12 10 3v6H45zm5 15h31'),
        'ascend': ARROW + path('M45 87h38'),
        'descend': rotate(ARROW + path('M45 87h38'), 180),
    },
    'train': {
        'train_speed_up': path('M40 45h31v28H40zm2 39 8-11m19 11-8-11m-14-18h18m11 2h13m-6-6v12'),
        'train_speed_down': path('M40 45h31v28H40zm2 39 8-11m19 11-8-11m-14-18h18m11 2h13'),
    },
    'swimming': {
        'swim': SWIM,
        'swim_fast': SWIM + path('M41 49h13m-15 8h8'),
        'leave_water': path('M61 42H49v27m0-14h12m-12 10h12m6-5h19m-7-7 7 7-7 7') + WAVE,
    },
    'diving': {
        'dive': path('M39 49q8-8 17 0t17 0 16 0m-25 5v33M52 75l12 12 12-12'),
        'surface': path('M39 78q8-8 17 0t17 0 16 0m-25-5V40M52 52l12-12 12 12'),
    },
    'jetpack': {
        'jetpack': path('M48 44h11v27H48zm21 0h11v27H69zm-10 6h10m-17 27 2 8 2-8m15 0 3 8 2-8'),
        'detach': path('M51 49h10v19H51zm16 0h10v19H67zM41 73l45-31m-22 31v13m-6-5 6 5 6-5'),
    },
    'parachute': {
        'deploy': path('M39 59q2-17 25-19 23 2 25 19zm0 0 25 25 25-25M53 59l11 25 11-25m-11 25v5'),
        'glide': path('M40 52q24-20 48 0m-48 0 24 23 24-23M53 44l11 31 11-31m-11 31v11'),
    },
    'special_vehicles': {
        'turret': path('M51 74V59h21l17-8m-49 23h45v11H40zm14-25a15 15 0 0 1 16-7m-4-6 4 6-5 5'),
        'mechanism_up': HOOK + path('M84 62V43m-6 6 6-6 6 6'),
        'mechanism_down': HOOK + path('M84 43v19m-6-6 6 6 6-6'),
        'mechanism_rotate': HOOK + path('M40 66a24 24 0 0 1 7-19m-6 0h7v8'),
        'mechanism_extend': path('M41 48h21v11h16m-10-10 10 10-10 10m10-10v19q7 0 7 7'),
        'pickup': HOOK + path('M42 72v-9m-5 4 5-5 5 5'),
        'drop': HOOK + path('M42 62v10m-5-4 5 5 5-5'),
        'fork_up': path('M43 44v39h42m-32-6h28M70 67V44m-8 8 8-8 8 8'),
        'fork_down': path('M43 44v39h42m-32-6h28m-11-33v23m-8-8 8 8 8-8'),
        'water_spray': path('M43 75h19l10-18-12-5zm29-18 7-4m-4 12 12-2m-10 8 11 2m-8-25 5-4'),
        'remote': path('M44 56h40v26H44zm8-2-5-16m3 31h12m-6-6v12m16-7h3m5 5h1'),
    },
    'minigames': {
        'tap_fast': path('M45 76h38M64 69V47m-10 9 10-10 10 10m-32-5-5-5m49 5 5-5'),
        'tap_alternate': path('M48 77V51m-8 9 8-9 8 9m24 17V51m-8 9 8-9 8 9M40 85h16m16 0h16'),
        'hold': circle(64, 64, 22) + path('M64 51v14l10 6'),
        'rhythm': path('M60 75V47l22-5v28m-22-15 22-5') + circle(54, 77, 6) + circle(76, 72, 6),
        'weights': path('M41 58v12m7-17v22m8-28v34m0-17h16m0-17v34m8-28v22m7-17v12'),
        'running_machine': path('M42 75h42l-5 9H39zm31 0 4-28h9') + circle(61, 45, 5) + path('m57 53-6 12-8 6m8-6 14 6m-8-18 10 5'),
        'basketball': circle(64, 64, 22) + path('M42 64h44M64 42v44M48 49q21 13 0 30m32-30q-21 13 0 30'),
        'billiards': circle(64, 64, 22) + path('M64 64a5 5 0 1 1 0-10 5 5 0 1 1 0 10 6 6 0 1 1 0 12 6 6 0 1 1 0-12'),
        'casino': path('M44 42h34l7 8v36H44zm20 11 9 11-9 11-9-11z'),
        'arcade': path('M64 70V51m-17 20h34v13H47zm-8 13h50m-35-5h6m13-2h2') + circle(64, 45, 6),
        'power': path('M40 78a24 24 0 0 1 48 0zm7-4h1m7-15h1m17 0h1m7 15h1m-18 4 12-13'),
    },
    'interactions': {
        'interact': HAND,
        'positive_response': path('M42 47h44v28H62L52 84v-9H42zm12 15h20m-10-8v16'),
        'negative_response': path('M42 47h44v28H62L52 84v-9H42zm12 15h20'),
        'recruit': circle(54, 52, 8) + path('M40 80q0-15 14-15t14 15m7-20h15m-7-7v14'),
        'follow': circle(48, 54, 7) + path('M38 79q0-14 10-14t10 14m7-14h24m-9-9 9 9-9 9'),
        'stay': circle(48, 54, 7) + path('M38 79q0-14 10-14t10 14m18-22v17m10-17v17'),
        'dismiss': circle(48, 54, 7) + path('M38 79q0-14 10-14t10 14m13-21 17 17m0-17L71 75'),
    },
    'cutscenes': {'skip_cutscene': path('m44 46 26 18-26 18zm34 0v36')},
    'menu': {
        'edit_controls': path('M42 48h22m-22 16h18m-18 16h12m4 0 3-10 20-20 7 7-20 20zm18-25 7 7'),
        'show_controls': path('M39 64q25-33 50 0-25 33-50 0z') + circle(64, 64, 8),
        'hide_controls': path('M42 61q21-23 44 0m-44 7q16 17 35 6m-32-28 38 38m-20-27a7 7 0 0 1 8 8'),
    },
    'joysticks': {
        'stick_base': circle(64, 64, 35) + path('M64 24v7m0 66v7M24 64h7m66 0h7'),
        'stick_thumb': circle(64, 64, 22) + circle(64, 64, 6),
    },
    'pedals': {'pedal_travel': PEDAL},
    'sliders': {'slider_track': path('M40 64h48') + circle(68, 64, 9)},
    'gauges': {'speed_gauge': path('M41 78a23 23 0 0 1 46 0zm23 0 13-14')},
}


@dataclass(frozen=True)
class Action:
    icon: str
    label: str
    behavior: str = 'press'


# Actions share an icon when their visual meaning is identical.
ACTIONS = {}


def actions(behavior, items):
    for item in items.splitlines():
        fields = item.split('|')
        identifier, label = fields[:2]
        ACTIONS[identifier] = Action(fields[2] if len(fields) == 3 else identifier, label, behavior)


actions('press', '''pause|Pausa
resume|Reanudar
map|Mapa
settings|Configuración
save|Guardar
back|Volver
confirm|Confirmar
cancel|Cancelar
camera|Cambiar cámara
camera_reset|Centrar cámara
interact|Interactuar
skip_cutscene|Omitir escena
edit_controls|Editar controles
hide_controls|Ocultar controles
show_controls|Mostrar controles
jump|Saltar
climb|Trepar
crouch|Agacharse
enter_vehicle|Entrar al vehículo
exit_vehicle|Salir del vehículo
weapon_next|Arma siguiente
weapon_previous|Arma anterior
reload|Recargar
target_lock|Fijar objetivo
target_next|Objetivo siguiente
target_previous|Objetivo anterior
melee|Cuerpo a cuerpo
attack_alt|Ataque secundario
photo|Fotografiar
positive_response|Respuesta afirmativa
negative_response|Respuesta negativa
recruit|Reclutar
follow|Ordenar seguimiento
stay|Ordenar permanecer
dismiss|Disolver grupo
radio_next|Emisora siguiente
radio_previous|Emisora anterior
nitro|Activar impulso
hydraulics|Activar suspensión
submission|Acción de actividad
landing_gear|Tren de aterrizaje
vtol|Cambiar modo VTOL
leave_water|Salir del agua
detach|Retirar propulsor
deploy|Desplegar paracaídas
pickup|Recoger
drop|Soltar
rhythm|Marcar ritmo
weights|Levantar peso
casino|Acción de mesa
arcade|Acción arcade
action|Acción contextual|interact''')

actions('hold', '''look_back|Mirar atrás
look_left|Mirar a la izquierda|left
look_right|Mirar a la derecha|right
sprint|Esprintar
fire|Disparar
aim|Apuntar
block|Bloquear
steer_left|Girar a la izquierda|left
steer_right|Girar a la derecha|right
accelerate|Acelerar
brake|Frenar
reverse|Marcha atrás
handbrake|Freno de mano
horn|Bocina
driveby|Disparar desde el vehículo|fire
hydraulics_up|Elevar suspensión|ascend
hydraulics_down|Bajar suspensión|descend
lean_forward|Inclinar hacia delante
lean_back|Inclinar hacia atrás
wheelie|Levantar rueda delantera
stoppie|Levantar rueda trasera
pedal|Pedalear
boat_throttle|Acelerar en el agua
pitch_up|Elevar morro
pitch_down|Bajar morro
roll_left|Alabeo a la izquierda
roll_right|Alabeo a la derecha
yaw_left|Guiñada a la izquierda
yaw_right|Guiñada a la derecha
throttle_up|Aumentar potencia
throttle_down|Reducir potencia
air_brake|Freno aéreo
aircraft_fire|Acción aérea primaria|fire
aircraft_alt_fire|Acción aérea secundaria|attack_alt
nozzle_up|Subir toberas
nozzle_down|Bajar toberas
train_speed_up|Aumentar velocidad ferroviaria
train_speed_down|Reducir velocidad ferroviaria
swim|Nadar
swim_fast|Nadar rápido
dive|Sumergirse
surface|Emerger
ascend|Ascender
descend|Descender
glide|Planear
turret_elevate|Elevar torreta|pitch_up
mechanism_up|Elevar mecanismo
mechanism_down|Bajar mecanismo
mechanism_rotate|Girar mecanismo
mechanism_extend|Extender mecanismo
fork_up|Elevar horquillas
fork_down|Bajar horquillas
water_spray|Pulverizar agua
hold|Mantener
running_machine|Acción de cinta''')

actions('repeat', '''menu_up|Arriba|up
menu_down|Abajo|down
menu_left|Izquierda|left
menu_right|Derecha|right
zoom_in|Aumentar zoom
zoom_out|Reducir zoom
pedal_fast|Pedalear rápido
tap_fast|Pulsación rápida
tap_alternate|Pulsación alternada''')

actions('release', '''throw|Lanzar
bmx_jump|Salto de bicicleta
basketball|Lanzar balón
billiards|Golpear bola''')

actions('axis', '''move_stick|Movimiento
steering_wheel|Dirección analógica
flight_stick|Alabeo y cabeceo
heli_stick|Inclinación y desplazamiento
jetpack|Desplazamiento con propulsor
turret|Girar torreta
dpad|Dirección
slider|Ajuste
power|Ajuste de potencia
remote|Dirección remota''')

actions('delta', 'camera_stick|Cámara flotante')


def control(action, anchor, x, y, size=58, hit=66, capability=None, widget='button'):
    item = dict(action=action, anchor=anchor, x=x, y=y, size=size, hit=hit, widget=widget)
    if capability:
        item['capability'] = capability
    return item


def left(action, x, y, **options):
    return control(action, 'left', x, y, **options)


def right(action, x, y, **options):
    return control(action, 'right', x, y, **options)


def stick(action='move_stick', widget='stick', x=115, y=419):
    return left(action, x, y, size=102, hit=116, widget=widget)


def keys(*rows):
    result = []
    for row, controls in enumerate(rows):
        for column, entry in enumerate(controls):
            if entry:
                action, _, capability = entry.partition(':')
                result.append(right(action, 70 + 77 * column, 466 - 77 * row, capability=capability))
    return result


def play(label, *groups, camera=True):
    controls = [right('pause', 61, 56, size=46, hit=54), *[item for group in groups for item in group]]
    if camera:
        controls += [right('camera', 126, 56, size=46, hit=54),
                     dict(control('camera_stick', 'right', 360, 300, widget='camera'),
                          width=136, height=236)]
    return dict(label=label, controls=controls)


LAYOUTS = {
    'on_foot': play('A pie', [stick(widget='dynamic_stick'), left('map', 58, 205)],
                    keys(('melee', 'sprint', 'jump'), ('aim', 'weapon_next', 'crouch'),
                         ('enter_vehicle:near_vehicle', 'interact:interaction', 'climb:obstacle'),
                         ('recruit:team', 'follow:team', 'stay:team'),
                         ('dismiss:team', 'positive_response:dialogue', 'negative_response:dialogue'))),
    # el ataque de la esquina segun el arma (solo uno se ve: la capacidad de su clase de arma)
    'combat': play('Combate', [stick(),
                               right('melee', 70, 466, capability='melee_weapon'),
                               right('throw', 70, 466, capability='throwable'),
                               right('photo', 70, 466, capability='camera_tool')],
                   keys(('fire:ranged', 'aim', 'jump'), ('sprint', 'weapon_next', 'crouch'),
                        ('enter_vehicle:near_vehicle', 'weapon_previous:switch_back', 'reload:reloadable'),
                        ('target_next:lock_on', 'target_previous:lock_on', 'attack_alt:alternate'))),
    'car': play('Automóvil', [stick('steering_wheel')], keys(('accelerate', 'brake', 'handbrake'),
                ('exit_vehicle', 'horn', 'reverse:reverse'), ('nitro:boost', 'driveby:passenger_action', 'submission:activity'),
                ('radio_next:radio', 'radio_previous:radio', 'hydraulics:suspension'),
                ('hydraulics_up:suspension', 'hydraulics_down:suspension'))),
    'car_buttons': play('Automóvil · dirección digital', [left('steer_left', 65, 438), left('steer_right', 144, 438)],
                        keys(('accelerate', 'brake', 'handbrake'), ('exit_vehicle', 'horn', 'reverse:reverse'),
                             ('look_left', 'look_right', 'look_back'))),
    'motorcycle': play('Motocicleta', [stick('steering_wheel')], keys(('accelerate', 'brake', 'handbrake'),
                       ('lean_forward', 'lean_back', 'exit_vehicle'), ('wheelie:shortcuts', 'stoppie:shortcuts', 'driveby:passenger_action'),
                       ('horn', 'radio_next:radio', 'radio_previous:radio'))),
    'bicycle': play('Bicicleta', [stick('steering_wheel')], keys(('pedal', 'brake', 'bmx_jump'),
                    ('pedal_fast', 'lean_forward', 'lean_back'), ('exit_vehicle', 'action:activity'))),
    'boat': play('Lancha', [stick('steering_wheel')], keys(('boat_throttle', 'brake', 'reverse:reverse'),
                 ('exit_vehicle', 'look_back', 'driveby:passenger_action'), ('action:activity',))),
    'plane': play('Avión', [stick('flight_stick')], keys(('throttle_up', 'throttle_down', 'air_brake:air_brakes'),
                  ('yaw_right', 'yaw_left', 'landing_gear:retractable_gear'), ('exit_vehicle', 'look_back'),
                  ('aircraft_fire:primary_tool', 'aircraft_alt_fire:secondary_tool', 'target_lock:lock_on'))),
    'plane_vtol': play('Aeronave VTOL', [stick('flight_stick')], keys(('throttle_up', 'throttle_down', 'vtol'),
                       ('yaw_right', 'yaw_left', 'landing_gear:retractable_gear'), ('nozzle_up', 'nozzle_down', 'exit_vehicle'),
                       ('aircraft_fire:primary_tool', 'aircraft_alt_fire:secondary_tool', 'target_lock:lock_on'))),
    'plane_buttons': play('Avión · inclinación digital', [left('roll_left', 58, 397), left('roll_right', 212, 397),
                          left('pitch_up', 135, 320), left('pitch_down', 135, 474)],
                          keys(('throttle_up', 'throttle_down', 'air_brake:air_brakes'),
                               ('yaw_right', 'yaw_left', 'landing_gear:retractable_gear'), ('exit_vehicle',))),
    'helicopter': play('Helicóptero', [stick('heli_stick')], keys(('ascend', 'descend', 'yaw_right'),
                       ('yaw_left', 'exit_vehicle', 'action:mechanism'),
                       ('aircraft_fire:primary_tool', 'aircraft_alt_fire:secondary_tool', 'target_lock:lock_on'))),
    'train': play('Tren', keys(('train_speed_up', 'train_speed_down', 'brake'),
                   ('horn:horn', 'reverse:reverse', 'exit_vehicle'), ('submission:activity',))),
    'swimming': play('Natación', [stick()], keys(('swim', 'swim_fast', 'dive'), ('leave_water:ledge', 'action:interaction'))),
    'diving': play('Buceo', [stick()], keys(('surface', 'dive', 'swim_fast'), ('camera_reset',))),
    'jetpack': play('Propulsor personal', [stick('jetpack')], keys(('ascend', 'descend', 'detach'),
                    ('fire:ranged', 'aim:ranged', 'yaw_right'), ('yaw_left',))),
    'parachute': play('Caída libre', [stick()], keys(('deploy', 'look_back'))),
    'parachute_deployed': play('Paracaídas desplegado', [stick()],
                               keys(('glide', 'lean_forward', 'lean_back'), ('steer_right', 'steer_left'))),
    'tank': play('Vehículo de orugas', [stick('steering_wheel'), left('turret', 225, 320, size=78, hit=85, widget='stick')],
                 keys(('accelerate', 'brake', 'fire'), ('exit_vehicle', 'turret_elevate:turret_pitch'))),
    'forklift': play('Montacargas', [stick('steering_wheel')], keys(('accelerate', 'brake', 'exit_vehicle'), ('fork_up', 'fork_down'))),
    'special_vehicle': play('Maquinaria', [stick('steering_wheel')], keys(('accelerate', 'brake', 'exit_vehicle'),
                            ('mechanism_up', 'mechanism_down', 'mechanism_rotate:rotation'),
                            ('mechanism_extend:extension', 'pickup:load', 'drop:load'))),
    'fire_engine': play('Vehículo de rescate', [stick('steering_wheel'), left('turret', 225, 320, size=78, hit=85, widget='stick')],
                         keys(('accelerate', 'brake', 'water_spray'), ('exit_vehicle', 'submission:activity'))),
    'remote_ground': play('Control remoto terrestre', [stick('remote')], keys(('accelerate', 'brake', 'action:mechanism'), ('exit_vehicle',))),
    'remote_air': play('Control remoto aéreo', [stick('flight_stick')],
                       keys(('throttle_up', 'throttle_down', 'action:mechanism'), ('yaw_right', 'yaw_left', 'exit_vehicle'))),
    'minigames': play('Actividades', [stick('dpad', widget='dpad')], keys(('confirm', 'cancel', 'interact'),
                      ('tap_fast:timing', 'tap_alternate:timing', 'hold:timing'), ('rhythm:rhythm', 'weights:exercise', 'running_machine:exercise'),
                      ('basketball:ball', 'billiards:cue', 'casino:table'), ('arcade:arcade',)), camera=False),
    'precision_activity': play('Actividad de precisión', [left('power', 120, 431, size=82, hit=90, widget='slider')],
                               keys(('confirm', 'cancel', 'billiards:cue'), ('basketball:ball', 'zoom_in', 'zoom_out')), camera=False),
    'menu': dict(label='Menú', controls=[left('menu_up', 133, 312), left('menu_down', 133, 466),
                 left('menu_left', 56, 389), left('menu_right', 210, 389),
                 *keys(('confirm', 'back', 'cancel'), ('settings', 'edit_controls', 'save:save_available'),
                       ('show_controls:overlay_hidden', 'hide_controls:overlay_visible', 'map:map_available'))]),
    'paused': dict(label='Pausa', controls=keys(('resume', 'settings', 'back'), ('edit_controls', 'save:save_available'))),
    'cutscenes': dict(label='Cinemática', controls=keys(('skip_cutscene:skippable',))),
    'loading': dict(label='Carga', controls=[]),
}

# The top band at the left remains available for HUD content in interactive profiles.
THEMES = {
    'olive': dict(glyph='#F1F5EE', shell='#1B201C', edge='#A2AE78', accent='#83AC5F',
                  normal=0.82, pressed=1.0, selected=0.95, disabled=0.34),
    'monochrome': dict(glyph='#FFFFFF', shell='#151719', edge='#DBE1E0', accent='#FFFFFF',
                       normal=0.87, pressed=1.0, selected=0.96, disabled=0.34),
}
