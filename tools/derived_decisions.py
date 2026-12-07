#!/usr/bin/env python3
"""Decisiones revisadas a mano: clase real de los accesos "campo de clase hija leido con un puntero a la base".

Cada entrada: (archivo, linea, desplazamiento, clase, motivo). La ruta del campo se calcula con el volcado de layouts
de la unidad (tools/record_layouts.py). Genera filas en .build/field-offsets/candidatos.csv con la columna "comun"
rellena, que tools/apply_field_offsets.py --candidatos aplica.
Uso: python -I tools/derived_decisions.py
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from field_offsets import LAYOUTS, OUT, tam_acceso  # noqa: E402
from record_layouts import Layouts, expresion_offsetof  # noqa: E402

DECISIONES = [
    # Inclinacion de moto (CBike::m_RideAnimData): solo en ramas de moto (AE_BIKE, VEH_SHD_BIKE, drive-by en moto)
    ("game_sa/Audio/Entities/AEVehicleAudioEntity.cpp", 2965, 0x648, "CBike", "rama AE_BIKE"),
    ("game_sa/Audio/Entities/AEVehicleAudioEntity.cpp", 5040, 0x648, "CBike", "sonido de bicicleta"),
    ("game_sa/Shadows.cpp", 1521, 0x648, "CBike", "case VEH_SHD_BIKE"),
    # Bicicleta: angulo de biela
    ("game_sa/Audio/Entities/AEVehicleAudioEntity.cpp", 5030, 0x820, "CBmx", "sonido de bicicleta (pedaleo)"),
    ("game_sa/Audio/Entities/AEVehicleAudioEntity.cpp", 5051, 0x820, "CBmx", "sonido de bicicleta (pedaleo)"),
    # Subtipo de vehiculo tras GetIsTypeVehicle()
    ("game_sa/Cam.cpp", 3485, 0x594, "CVehicle", "GetIsTypeVehicle() && subtipo == 6 (barco)"),
    ("game_sa/Cam.cpp", 3788, 0x594, "CVehicle", "GetIsTypeVehicle() && subtipo == 3"),
    ("game_sa/Coronas.cpp", 191, 0x594, "CVehicle", "GetIsTypeVehicle() && subtipo == 9 (moto)"),
    ("game_sa/Coronas.cpp", 192, 0x5CC, "CBike", "subtipo 9 (moto): matriz de inclinacion"),
    # Vortex (modelo 0x21B) es un CPlane
    ("game_sa/CarCtrl.cpp", 5017, 0x994, "CPlane", "modelo 0x21B (Vortex)"),
    ("game_sa/CarCtrl.cpp", 5018, 0x988, "CPlane", "modelo 0x21B (Vortex)"),
    # Nodos de puerta: solo si VEHICLE_TYPE_AUTOMOBILE
    ("game_sa/CarEnterExit.cpp", 476, 0x674, "CAutomobile", "m_nVehicleType == VEHICLE_TYPE_AUTOMOBILE"),
    ("game_sa/CarEnterExit.cpp", 477, 0x66C, "CAutomobile", "m_nVehicleType == VEHICLE_TYPE_AUTOMOBILE"),
    # El objeto se acaba de construir como CHeli
    ("game_sa/Entity/Vehicle/Plane.cpp", 637, 0x9B0, "CHeli", "::new CHeli"),
    ("game_sa/Entity/Vehicle/Plane.cpp", 637, 0x9B4, "CHeli", "::new CHeli"),
    ("game_sa/Entity/Vehicle/Plane.cpp", 637, 0x9A8, "CHeli", "::new CHeli"),
    # Remolque
    ("game_sa/Entity/Vehicle/Vehicle.cpp", 8368, 0x9EC, "CTrailer", "m_nVehicleSubType == VEHICLE_TYPE_TRAILER"),
    # Objeto sujetado (GetType() == ENTITY_TYPE_OBJECT)
    ("game_sa/Interiors/Interior_c.cpp", 2474, 0x140, "CObject", "ENTITY_TYPE_OBJECT"),
    ("game_sa/Interiors/Interior_c.cpp", 2478, 0x150, "CObject", "ENTITY_TYPE_OBJECT"),
    # Modelo de peaton (ChooseCivilianCoupleOccupations)
    ("game_sa/Population.cpp", 2125, 0x28, "CPedModelInfo", "modelo de peaton"),
    # Traccion: rama "no automovil" del comando (motos)
    ("game_sa/Scripts/Commands/RunningScriptCommands1000To1099.cpp", 184, 0x794, "CBike", "vehiculo no automovil"),
    # Creador del disparo: un peaton
    ("game_sa/ShotInfo.cpp", 148, 0x47C, "CPed", "m_pCreator (peaton): inteligencia"),
    # Subtarea de una tarea compleja
    ("game_sa/Tasks/Task.cpp", 127, 0x8, "CTaskComplex", "m_pSubTask"),
    ("game_sa/Tasks/Task.cpp", 157, 0x8, "CTaskComplex", "m_pSubTask"),
]


def main() -> int:
    filas = []
    lay_cache: dict[str, Layouts] = {}
    accesos = {(r["archivo"], int(r["linea"]), int(r["desplaz"], 16)): r
               for r in csv.DictReader((OUT / "accesos.csv").open(encoding="utf-8"))}
    for rel, linea, off, clase, motivo in DECISIONES:
        # el archivo exacto puede estar en otra carpeta: se busca por el final de la ruta
        clave = next((k for k in accesos if k[0].endswith(rel.split("/")[-1]) and k[1] == linea and k[2] == off), None)
        if clave is None:
            print(f"no encontrado: {rel}:{linea} {off:#x}")
            continue
        r = accesos[clave]
        dump = LAYOUTS / (clave[0].replace("/", "__") + ".txt")
        if clave[0] not in lay_cache:
            lay_cache.clear()
            lay_cache[clave[0]] = Layouts.desde_texto(dump.read_text(encoding="utf-8", errors="replace"))
        lay = lay_cache[clave[0]]
        res = lay.resolver(clase, off, tam_acceso(r["tipo_acceso"]))
        expr = expresion_offsetof(lay, clase, res) if res else None
        if not expr:
            print(f"sin campo: {rel}:{linea} {off:#x} en {clase}")
            continue
        print(f"{clave[0]}:{linea} {off:#x} -> {expr}   ({motivo})")
        filas.append([clave[0], linea, r["base"], r["desplaz"], r["tipo_acceso"], r["tipo_objeto"], 1, clase, expr, motivo])
    with (OUT / "candidatos.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["archivo", "linea", "base", "desplaz", "tipo_acceso", "tipo_base", "n", "comun", "offsetof", "candidatos"])
        w.writerows(filas)
    print(f"{len(filas)} decisiones -> candidatos.csv")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
