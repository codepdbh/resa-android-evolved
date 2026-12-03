# Auditoría del ejecutable y los datos del juego

Fecha: 03/12/2026. Herramienta: [`scripts/audit_game.py`](../scripts/audit_game.py) (solo lectura, biblioteca estándar de Python). Informe completo en JSON: `.build/audit/game_audit.json` (no versionado).

```powershell
python -I scripts/audit_game.py "Gta SA/GTA San Andreas" --json .build/audit/game_audit.json
```

La copia está en `Gta SA/GTA San Andreas/`, no en `gtasa/`. Ambas rutas están en `.gitignore`. No se escribió nada dentro de la carpeta del juego.

## 1. Resultado principal

| Dato | Valor |
| --- | --- |
| Archivo | `gta_sa.exe` |
| Tamaño | **14.405.632 bytes** |
| SHA-256 | `8c609f108ad737deffbd0d17c702f5974d290c4379de742277b809f80350da1c` |
| ¿Es el «Compact» de GTA Reversed (5.189.632 B)? | **No** |
| ¿Es el exe de referencia de ReSA? | **No**. ReSA usa el Compact, SHA-256 `72ae59e44c761389e354a50dc6215e964fe771121e2f4b1877273a493ceecc9b`. |
| Protección | **SecuROM**: tiene una sección `.securom` y el código está cifrado. |

Conclusión: es un ejecutable original 1.0 protegido con SecuROM. Su código (`.text`, entropía 7,998 sobre 8) está cifrado en disco, así que no sirve para leer funciones, tablas ni datos de forma estática. GTA Reversed y ReSA en modo ASI no funcionarán con él: su README avisa de «random crashes» con cualquier exe que no sea el Compact.

Se descartan por diseño, siguiendo las reglas del proyecto:

- descifrar o desactivar SecuROM;
- descargar un exe Compact u otro ejecutable modificado de fuentes no autorizadas.

## 2. Cabecera PE

| Campo | Valor |
| --- | --- |
| Arquitectura | i386 (PE32) |
| Fecha de enlace | 1114698122 (28/04/2005) |
| Enlazador | MSVC 7.0 |
| ImageBase | `0x00400000` |
| Tamaño de la imagen | 18.313.216 B |
| Entry point | RVA `0xEFFE40`, VA `0x012FFE40`, en la sección **`.init`** (código del cargador de la protección, no el `WinMainCRTStartup` del juego) |
| Relocations | **Ausentes** (`IMAGE_FILE_RELOCS_STRIPPED`). La imagen solo puede cargarse en `0x400000`. |
| Exportaciones | Ninguna |
| Recursos | `.rsrc` RVA `0x8B0000`, 1.312 B (icono y el diálogo de selección de dispositivo) |
| Subsistema | 2 (GUI de Windows) |

### Secciones

| Sección | VA (RVA) | Tamaño virtual | Tamaño en disco | Permisos | Entropía | Interpretación |
| --- | --- | ---: | ---: | --- | ---: | --- |
| `.text` | `0x1000` | 4.545.754 | 4.546.560 | CODE X R | **7,998** | Código del juego, cifrado |
| `_rwcseg` | `0x457000` | 1.105 | 4.096 | CODE X R | 2,94 | Segmento de código de RenderWare |
| `.rdata` | `0x458000` | 307.868 | 311.296 | R | 5,54 | Constantes |
| `.data` | `0x4A4000` | 4.166.708 | 262.144 | R W | 4,72 | Datos inicializados y `.bss` |
| `_TEXT_HA` | `0x89E000` | 68.226 | 69.632 | R W | 6,54 | Datos de RenderWare |
| `_rwdseg` | `0x8AF000` | 8 | 4.096 | R W | 0 | |
| `.rsrc` | `0x8B0000` | 1.312 | 4.096 | R | 1,54 | Recursos |
| `.text` (2.ª) | `0x8B1000` | 6.593.312 | 6.594.560 | CODE X R **W** | **7,995** | Añadida por la protección, cifrada |
| `.init` | `0xEFB000` | 22.704 | 24.576 | CODE X R W | 6,10 | Arranque de la protección |
| `.data` (2.ª) | `0xF01000` | 2.442.180 | 2.445.312 | X R W | 2,93 | Añadida por la protección |
| `.securom` | `0x1156000` | 135.168 | 135.168 | CODE X R W | 6,47 | SecuROM |

Las cinco primeras secciones coinciden en dirección con el layout 1.0 US que describen GTA Reversed y ReSA (`.rdata` en `0x858000` de VA, IAT en `0x858000`). Por eso las **direcciones** de la documentación de esos proyectos son válidas como referencia para este binario. El **contenido** de `.text`, en cambio, no es legible.

### Importaciones

| DLL | Funciones |
| --- | ---: |
| `kernel32.dll` | 156 |
| `user32.dll` | 56 |
| `advapi32.dll` | 24 |
| `ws2_32.dll` | 10 (por ordinal) |
| `vorbisfile.dll` | 7 |
| `winmm.dll` | 4 |
| `ole32.dll`, `version.dll` | 3 cada una |
| `eax.dll` | 1 (ordinal 6) |
| `gdi32.dll` | 1 |

Faltan `d3d9.dll`, `dinput8.dll`, `dsound.dll` y `ddraw.dll`. El juego los usa, pero esta tabla de importación es la del envoltorio de la protección. El exe desprotegido los importa directamente: ReSA documenta 7 de D3D9, 7 de DINPUT8, 8 de DSOUND y 10 de DDRAW.

## 3. Datos del juego

| Carpeta | Archivos | Tamaño |
| --- | ---: | ---: |
| `anim/` | 3 | 282 MB |
| `audio/` | 32 | 3.479 MB |
| `data/` | 274 | 21 MB |
| `models/` | 93 | 1.202 MB |
| `movies/` | 2 | 25 MB |
| `text/` | 5 | 3,9 MB |
| `ReadMe/` | 1 | 38 KB |

Archivos clave, todos presentes:

| Archivo | Tamaño (B) |
| --- | ---: |
| `data/script/main.scm` | 3.079.599 |
| `data/script/script.img` | 581.632 |
| `models/gta3.img` | 940.064.768 |
| `models/gta_int.img` | 150.024.192 |
| `models/player.img` | 66.738.176 |
| `anim/ped.ifp` | 1.433.248 |
| `anim/anim.img` | 10.942.464 |
| `text/american.gxt` | 738.256 |
| `audio/config/bankslot.dat` | 216.902 |
| `data/gta.dat`, `default.ide`, `handling.cfg`, `timecyc.dat` | presentes |
| `models/coll/peds.col`, `models/fonts.txd`, `models/hud.txd` | presentes |

DLL presentes junto al exe: `eax.dll`, `ogg.dll`, `vorbis.dll` y `vorbisFile.dll`.

Los datos parecen completos para la versión PC. Un motor independiente, que es lo que necesita el port de Android, solo usa estos datos y nunca el exe. La comparación byte a byte de `main.scm` y de los `.img` con los que usan las pruebas de ReSA queda pendiente, porque ReSA no publica sus hashes. Se pueden calcular con `--hash-key-files`.

## 4. Consecuencias para el plan

1. **No se pueden reproducir las pruebas en Windows en modo ASI** (GTA Reversed y la validación par a par de ReSA): ambos requieren el exe Compact.
2. **El ejecutable independiente de ReSA no necesita el exe.** La imagen de datos va incrustada en el código fuente (`source/game_sa/DatosExe/Imagen/*.cpp`, generada del Compact por su autor). Con esta copia de datos se puede intentar compilarlo y ejecutarlo en Windows. Véase [ENGINE_COMPARISON.md](ENGINE_COMPARISON.md).
3. **Para Android el exe no importa**: el motor ARM64 debe quedar libre de direcciones fijas (sección 5 de [ENGINE_COMPARISON.md](ENGINE_COMPARISON.md)). Los únicos insumos del usuario son los datos (`anim`, `audio`, `data`, `models`, `movies`, `text`).
4. Las tablas que el motor lee del exe no pueden extraerse de este binario, porque está cifrado. Cuando haya que tipar o regenerar esas tablas, la fuente será la imagen versionada en ReSA. Esa imagen contiene bytes del ejecutable de Rockstar: véase la sección de licencias de [ENGINE_COMPARISON.md](ENGINE_COMPARISON.md).
