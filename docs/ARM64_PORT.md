# Port a Android ARM64

Fecha de inicio: 03/12/2026. Estado: **en curso. El motor todavía no compila para aarch64.**

## 1. Dónde está el código

- Rama `android-port` de ReSA, partiendo de `d9b2031e`, como *worktree* en `engine/resa`. Sparse checkout: sin `reversing/` ni `docs/` pesados.
- `upstream/resa` sigue intacto como referencia.
- Los cambios del port **no están confirmados en git todavía** (no hay commits del usuario en esta rama).

## 2. Herramientas

| Herramienta | Uso |
| --- | --- |
| [`tools/fixed_address_inventory.py`](../tools/fixed_address_inventory.py) | Inventario de accesos por dirección fija, por forma y región. Salida en `.build/audit/resa_direcciones.{csv,json}`. |
| [`tools/arm64_probe.py`](../tools/arm64_probe.py) | Censo de errores con `clang++ --target=aarch64-linux-android26 -fsyntax-only` (NDK r29, clang 21), en paralelo y con prioridad baja. Salida en `.build/arm64-probe/`. |

## 3. Inventario de direcciones fijas (ReSA `d9b2031e`)

| Forma | Usos | Tratamiento en ARM64 |
| --- | ---: | --- |
| Registro de hooks `RH_Scoped*Install` | 13.562 | **Hecho**: macros vacías con `NOTSA_PORT_ANDROID` |
| `StaticRef<T>(0x…)` | 2.845 | Almacén de datos «invitados» (sección 5) |
| Acceso crudo `*(T*)0x…` / `reinterpret_cast<T*>(0x…)` | 542 | Igual que `StaticRef` |
| Llamada por puntero `((fn)0x…)(…)` | 137 | Sustituir por la función C++ reconstruida |
| `plugin::Call*` | 5 | Igual |

Por región, sin contar los hooks: `.bss` 2.643, `.data` 649 y `.rdata` 80. Son 2.089 direcciones de datos únicas. Los archivos con más accesos son de RenderWare (`rwcore.cpp` 625, `rpworld.cpp` 170), seguidos de `Cam.cpp` (280) y `CarCtrlGenerateOneRandomCar.inl` (132).

## 4. Datos iniciales del exe: se extraen de la copia del usuario

ReSA incrusta en su código fuente los datos de `.rdata`, `.data`, `_TEXT_HA` y `.rsrc` del exe Compact (640.512 bytes en 16 trozos). Comparados byte a byte con el `gta_sa.exe` 1.0 con SecuROM del usuario, que no tiene cifradas las secciones de datos:

- **576.894 de 640.512 bytes iguales (90,07 %)**. Ocho trozos son idénticos al 100 % o casi.
- Las diferencias se concentran en `0x888000`–`0x8A4000` (final de `.rdata` y zona de importaciones), por la protección.
- Solo 426 de los 14.719 objetos de datos que inventaría ReSA tienen algún byte distinto, y solo 17 direcciones usadas por el código caen a menos de 16 bytes de una diferencia. Hay que revisarlas.

Consecuencia: **el APK no necesita llevar bytes del exe de Rockstar.** El importador de Android leerá esas secciones del `gta_sa.exe` del usuario, que no está cifrado en esas zonas. Los 17 casos se resolverán con valores tipados en código o con una tabla de correcciones, cuando sean constantes del juego y no de la protección.

## 5. Estrategia para los datos por dirección (diseño, no implementado)

Almacén de datos invitados (`GuestData`):

1. Una tabla generada con los objetos de datos del exe: dirección, tamaño de 32 bits y si contiene punteros. La fuente es `docs/DatosExe/objetos.csv` de ReSA más el inventario propio.
2. `StaticRef<T>(addr)` en 64 bits devuelve el almacén **propio** del objeto que contiene `addr`, más el desplazamiento. El tamaño es `max(tamaño de 32 bits, sizeof(T) del host)`. Así se conservan los accesos a campos o elementos por dirección.
3. El valor inicial se copia de la imagen extraída de la copia del usuario. Solo es válido tal cual en tipos sin punteros. Los objetos con punteros (328 `StaticRef` con tipo puntero probable, más las tablas de `datos-tablas-punteros-codigo.csv` de ReSA) se inicializan con valores tipados.
4. Las direcciones se resuelven una vez: `static auto& x = …` ya es la forma dominante. Para los usos en bucles se reescribirá a `StaticRef<T, 0xADDR>()`, con caché estática por dirección.

Alternativa descartada: reservar memoria en las direcciones bajas originales. En ARM64 los objetos con punteros cambian de tamaño y se pisarían entre sí. Esto ya ocurrió en ReSA con objetos de 4 bytes usados como estructuras, y lo corrigieron con `DATOSEXE_VISTA`.

## 6. RenderWare: núcleo de ReSA y driver GLES3 nuevo

Medido en `game_sa/RenderWare`: 55.267 líneas.

- El núcleo (`rwplcore`, `rphanim`, `rtanim`, `rpuvanim`, `rtdict`, `rwtexdict`, `rtbmp` y `rtpng`) no tiene referencias a D3D9.
- `rwcore.cpp`, de 14.905 líneas, mezcla el núcleo con el driver D3D9 (1.123 referencias).
- También usan D3D9 `rpworld` (161), `rpmatfx` (117), `rpskin` (58) y los `D3D9Raster*`.

Decisión: **conservar el núcleo RenderWare de ReSA**, que tiene la misma estructura que el RenderWare del exe y que el código del juego usa campo a campo, y **escribir un driver GLES3**. El driver sustituye rasters, texturas, `Im2D` e `Im3D`, cámara y las tuberías de átomos, skin, MatFX y edificios. Se toma como base de código el backend `gl3` de librw (MIT), y como referencia de integración, openSA.

Esto cambia la recomendación de [ENGINE_COMPARISON.md](ENGINE_COMPARISON.md) («librw con plugins de SA»). Con librw puro habría que adaptar a la estructura de librw todos los accesos del juego a los campos de RenderWare, como hizo re3 con `fakerw`, pero sobre unas 3 veces más código.

## 7. Cambios ya hechos en `android-port`

| Archivo | Cambio | Efecto en Windows |
| --- | --- | --- |
| `source/port/win32_compat.h` (nuevo) | Tipos de Win32 y palabras clave de MSVC; no emula ninguna función | Ninguno (`#ifndef _WIN32`) |
| `source/port/d3d9_types.h` (nuevo) | Tipos D3D9 **opacos** para que las cabeceras de RenderWare se analicen; es transitorio | Ninguno |
| `app/platform/win/winincl.h` | Fuera de Windows incluye `port/win32_compat.h` | Ninguno |
| `StdInc.h`, `RenderWare/rw/skeleton.h`, `rtfsyst.h` | `Windows.h` y `d3d9.h` solo con `_WIN32` | Ninguno |
| `Base.h` | `VALIDATE_SIZE` y `VALIDATE_OFFSET` vacíos en Android de 64 bits; nueva `VALIDATE_FORMAT_SIZE` para formatos de archivo | Ninguno |
| `reversiblehooks/ReversibleHooks.h` | Macros `RH_*` vacías con `NOTSA_PORT_ANDROID` | Ninguno |
| `HookSystem.h` | Parches de memoria solo con `_WIN32` | Ninguno |
| 32 archivos | `operator new(unsigned/uint32 …)` pasa a `size_t` (37 sitios); `extern alignas(N)` pasa a `alignas(N) extern` (15 sitios) | Ninguno: en x86 `size_t` es `unsigned int` |

## 8. Censo de errores: frentes abiertos

Primera unidad de prueba: `game_sa/Clock.cpp`, que arrastra todo `StdInc.h`. Errores restantes por tipo:

| Frente | Ejemplos | Solución prevista |
| --- | --- | --- |
| Datos de 32 bits | `DATOSEXE_VISTA`: objeto de 4 bytes usado como puntero (`CQuadTreeNode` pool) | Almacén de datos invitados (sección 5) |
| Sincronización de Windows | `CONDITION_VARIABLE` (`CdStreamInfo.h`), `LocalFree`/`LPTR` (`Queue.h`), `GetACP` | `std::condition_variable` y `std::thread`, la libc y una abstracción de plataforma |
| DirectInput | `LPDIRECTINPUT8` en `skeleton.h` | Entrada por SDL3 y por el sistema táctil de `native/input` |
| Plantillas que solo acepta MSVC | Búsqueda en dos fases (`m_FirstFreeSlot`, `typename` dependiente), `enum` declarado por adelantado sin tipo, tipo incompleto | Correcciones de C++ estándar, válidas también en MSVC |
| C++23 de la libc++ del NDK | `std::views::enumerate` | Polyfill en `port/` |
| CRT seguro de MSVC | `strcpy_s` con 2 argumentos (plantilla de array) | Plantillas equivalentes en `port/` |
| Asserts de tamaño crudos | 2.329 `static_assert(sizeof…)` fuera de la macro, muchos en `DatosExe/Verif*` y `Crt/` | `Verif*` y `Crt/` no se compilan en Android; el resto se revisa caso a caso |

Archivos que **no** formarán parte del build de Android, porque se sustituyen:

- `app/platform/win/*` (ventana, D3D9, DirectInput);
- `game_sa/Crt/*` (CRT del exe), `DatosExe/Imagen/*` y `DatosExe/Verif*`;
- `RenderWare/D3D9*` y la parte D3D9 de `rwcore`;
- `Audio/Loaders/MfPcmReader` (Media Foundation), `oswrapper_win`, `toolsmenu` (ImGui de depuración) y `PluginBase`.

## 9. Próximos pasos

1. Corregir las cabeceras comunes hasta que `Clock.cpp` analice sin errores.
2. Ejecutar el censo completo de `game_sa/`, cuyo coste en CPU se nota (prioridad baja), y ordenar los frentes por número de archivos bloqueados.
3. Implementar `GuestData` y el extractor de la imagen de datos desde `gta_sa.exe`, que también usará el importador de Android.
4. Separar `rwcore.cpp` en núcleo y driver, y empezar el driver GLES3.
5. Plataforma Android: SDL3, OpenAL y rutas sin distinguir mayúsculas, reutilizando re3 y reVC Android Evolved.
