# Comparación de motores: GTA Reversed y ReSA

Fecha: 03/12/2026. Los clones están en `upstream/`, que no se versiona. Todas las cifras de este documento se midieron sobre esos commits, salvo las que se citan de la documentación de ReSA, que se marcan como tales.

## 1. Commits analizados

| | GTA Reversed | ReSA (pedrokilo) |
| --- | --- | --- |
| URL | https://github.com/gta-reversed/gta-reversed | https://github.com/pedrokilo/ReSA |
| Rama | `master` | `main` |
| Commit | `7beed6d04dc4a113dcce06e096c1d432882896de` (29/11/2026) | `d9b2031e99aaaa4ba991c63fdaa2c3c2117bb2e7` (26/11/2026) |
| Clon | `--depth 200` | `--filter=blob:none` con sparse checkout (sin `reversing/` ni CSV pesados) |
| Tamaño | normal | ~16 GB de historial y 1,1 GB en HEAD, de los que 1 GB es evidencia en `reversing/` |
| Licencia | **ningún archivo LICENSE** | **ningún archivo LICENSE** (la API de GitHub devuelve `license: null`) |

### Ancestro común

**No hay ancestro común en git.** ReSA no es un fork:

- su primer commit es `f6887a3d` («Initial commit», 15/09/2026);
- el segundo es `59926487` («Import gta-reversed with CVehicle reconstruction and validation», 22/09/2026), que copia el árbol de GTA Reversed.

El commit de GTA Reversed más cercano anterior a esa importación es `c2caf655` (15/09/2026). Desde entonces GTA Reversed tiene **420 commits** que ReSA no contiene. Muchos son terminaciones de clases (`CPickups`, `CTaskSimpleUseGun`, `CCarEnterExit`, `CRopes`…) y correcciones (`CPhysical::ApplyCollision`, índice de pasajero -1). ReSA tiene 1.814 commits de un solo autor.

## 2. Métricas de código

| Métrica | GTA Reversed | ReSA |
| --- | ---: | ---: |
| `.cpp` en `source/` | 1.039 | 1.219 |
| Funciones con hook (catálogo) | 8.949, de ellas 8.398 reimplementadas (93,8 %) | 13.511 reconstruidas, 11.800 con evidencia de validación (cifra propia de ReSA) |
| Llamadas `plugin::Call*` al exe | **554** | **34** |
| Llamadas a direcciones fijas en RenderWare (`rwcore`, `rpworld`, `rwplcore`…) | ~770 direcciones `0x…` (RenderWare entero vive en el exe) | reconstruido en C++: 795/795 funciones según ReSA; 168 de 1.582 entradas validadas |
| `StaticRef<…>(0xADDR)` (globales por dirección fija) | 2.385 | 2.988 |
| `VALIDATE_SIZE` (tamaños x86 fijados) | 794 | 817 |
| `__asm` | 11 | 19 (ninguno en `source/game_sa`, según ReSA) |
| Archivos que usan D3D9 | 16 | 30 |

Pendientes de GTA Reversed por clase (los primeros de `docs/hooks.json`): `CCarCtrl` 83, `Interior_c` 51, `CCam` 25, `InteriorGroup_c` 21, `CTrain` 19, `CBike` 18, `CPlayerPed` 15, `CRunningScript` 15, `CGenericGameStorage` 14, `CGarage` 14 y `CStats` 13. El 93,8 % cubre **solo las funciones registradas con hook**: RenderWare, el CRT y las funciones sin catalogar quedan fuera de esa cifra.

## 3. «Standalone» en cada repositorio

### GTA Reversed

`GTASA_STANDALONE` **no produce un juego**. En `source/app/platform/win/WinMain.cpp`, la rama que no es `DUMP_HOOKS_ONLY` registra «This executable is meant to be used for dumping hooks only» y devuelve 1. El producto real es una DLL `.asi` que se inyecta en el exe Compact. Las opciones `GTASA_USE_SDL3` y `GTASA_WITH_OPENAL` existen y están en OFF por defecto.

### ReSA

Tiene un objetivo distinto: **`GTASA_STANDALONE_EXE`**, que genera `gta_sa_standalone.exe` (`source/app/platform/win/StandaloneExe.cpp`). Funciona así:

1. Es un EXE x86 de **base fija `0x400000`**. Reserva el rango de la imagen original y rellena el código original (`0x401000`–`0x857000`) con `INT3`.
2. En un callback TLS copia a sus **direcciones originales** las secciones de datos del exe (`.rdata`, `.data`, `_TEXT_HA`, `_rwdseg`, `.rsrc`). Las toma de arreglos C++ incrustados (`source/game_sa/DatosExe/Imagen/ImagenDatos00–15.cpp`, unos 2 MB de fuente generados del exe Compact).
3. Arranca el CRT reconstruido y `NOTSA_WinMain`. Los hooks escriben `JMP` sobre la reserva de `INT3`. Si se ejecutara cualquier instrucción original sin reemplazo, se registraría como excepción.

Evidencia citada de ReSA (`docs/CodigoVivoExe/sin-original.md`, 24/11/2026; **no reproducida aquí**):

- arrancó y se mantuvo 334 s en estado de juego 9;
- ejecutó 0 instrucciones originales y abrió 0 veces `gta-sa.exe`;
- las capturas muestran Ganton con texturas correctas.

ReSA declara **sin verificar**:

- misión 1 completa;
- mando real;
- mapa grande;
- guardar y cargar (guardar y recargar no terminó);
- 244 a 290 objetos de datos sin ejercitar.

Hay además una caída al cerrar el juego en `CEntity::CleanUpOldReference`. Esa prueba enlazó objetos `.obj` ya compilados con un script (`enlazar.cmd`) y no con una compilación CMake limpia completa. La configuración local del autor usa rutas absolutas `D:\`/`E:\` en el runner.

## 4. Decisión: base de integración

**Base principal: ReSA `main` @ `d9b2031e`.**

Motivos:

1. **Es el único con ejecución medida sin el exe original.** GTA Reversed no tiene ningún modo independiente.
2. **RenderWare está en C++** en lugar de llamadas a `0x7Exxxx`/`0x80xxxx`. Con GTA Reversed habría que sustituir unas 770 llamadas a RenderWare antes de compilar en otra arquitectura.
3. **Le quedan 34 llamadas `plugin::Call*` frente a 554.**
4. Ya empezó lo que exige ARM64: mover globales del exe a **objetos propios** (`source/game_sa/DatosExe/DataInicializada*`, `DataBss*`, `RdataConstantes`). Según su `docs/DatosExe/resumen.json`, hay 14.719 objetos inventariados con su sección y sus referencias.
5. No requiere el exe Compact para compilar ni ejecutar el independiente. El usuario no lo tiene ([GAME_BINARY_AUDIT.md](GAME_BINARY_AUDIT.md)).

**GTA Reversed se incorpora de forma selectiva**, no fusionando las ramas:

- Las dos ramas no comparten historial y ReSA ha reorganizado mucho (`DatosExe`, CRT, SilentPatch, validación).
- Se revisarán los 420 commits posteriores a `c2caf655`, clase por clase, y solo cuando una clase de ReSA tenga una desviación conocida o falle en el port.
- Antes de portar una función de GTA Reversed, hay que comprobar que ReSA no tenga ya una versión validada. La de ReSA prevalece si tiene evidencia.
- No se mantendrán dos motores: `upstream/gta-reversed` es solo referencia.

Qué viene de cada sitio:

| Componente | Origen |
| --- | --- |
| Lógica del juego (`source/game_sa`) | ReSA |
| RenderWare: lectura de datos (DFF, TXD, plugins) | ReSA como referencia de comportamiento; **librw** como implementación portable (véase la sección 5) |
| RenderWare: dispositivo D3D9 | Se sustituye por el backend GLES3 de librw. Se mantiene en Windows para comparar. |
| CRT del exe (`ExeCrt`), x87 | ReSA. En ARM64 se sustituye por la libc o libc++ de bionic, conservando los redondeos documentados. |
| Correcciones posteriores a 09/2026 | GTA Reversed, cherry-pick manual con revisión |
| SilentPatch | ReSA (MIT, con atribución en `THIRD_PARTY_NOTICES.md`; se puede desactivar con `GTASA_SILENTPATCH=0`) |
| Entrada táctil, lanzador, Android | Este proyecto (`native/`, `android/`, `assets/`) |

## 5. Lo que falta para ARM64: el bloqueo principal

El independiente de ReSA solo funciona en **x86 de 32 bits con la imagen en `0x400000`**. No es portable tal como está:

| Problema | Magnitud medida en ReSA | Qué exige en ARM64 |
| --- | --- | --- |
| Globales por dirección (`StaticRef<T>(0x…)`) | 2.988 usos en el código; 5.071 referencias `StaticRef` en su inventario de datos, más 2.172 literales y 381 `reinterpret_cast` | Convertir cada una en una variable C++ real con su inicializador tipado. ReSA ya hizo una parte en `DatosExe/Data*`. |
| Imagen de datos copiada a direcciones fijas | 15 trozos (`ImagenDatos*.cpp`) | Desaparece. Los datos con punteros internos (tablas de punteros a código, vtables) necesitan conversión, porque en la imagen son punteros de 32 bits a direcciones del exe. ReSA lo inventaría en `datos-tablas-punteros-codigo.csv`. |
| Tamaños x86 fijados | 817 `VALIDATE_SIZE` | Separar las estructuras serializadas (partidas, `.dat`, scripts, IMG, COL), que conservan su formato, de los objetos de memoria. En estos se relajan o se condicionan a 32 bits los `static_assert` (sección 36 de las instrucciones). |
| Hooks y `RH_ScopedInstall` | miles | Se compilan sin efecto fuera del modo ASI (macro vacía en el destino Android). |
| Script VM | `CRunningScript` guarda IP y punteros a `ScriptSpace` como enteros de 32 bits | Hay que auditarlo: los opcodes y las partidas usan desplazamientos de 32 bits. |
| Partidas | `CGenericGameStorage` serializa bloques de memoria | Serialización explícita campo a campo (sección 45). |
| D3D9, DirectInput, DirectSound, Win32 | 30 archivos con D3D9; `WinMain` y `Pad` usan XInput y DirectInput | librw GL3/GLES3, SDL3, OpenAL. GTA Reversed y ReSA ya tienen las opciones `GTASA_USE_SDL3` y `GTASA_WITH_OPENAL`, sin verificar. |
| `__asm`, `__thiscall` | 19 `__asm` (fuera de `game_sa`) | Excluir del destino ARM64. |

Es el trabajo que hicieron re3 y reVC, pero sobre unas 3 veces más código. **Ninguno de los dos upstream lo ha empezado para 64 bits.** `gta-android/gta-reversed-android`, citado en las instrucciones, queda pendiente de revisar, por si ya resolvió parte.

### PCRecomp

Con la lógica del juego reconstruida al 100 % en C++ (según ReSA), PCRecomp **no aporta nada a la ruta crítica**. ReSA excluye 150 funciones del juego y 61 de RenderWare por no ser reconstruibles en C++ puro (`__usercall`, saltos, bloques de la protección), y las documenta como cubiertas por sus llamadoras o sustituidas. Además, la recompilación estática necesitaría un `.text` legible, y el exe del usuario está cifrado. Se reevaluará solo si aparece una función sin equivalente en C++.

### RenderWare: librw frente a la reconstrucción de ReSA

ReSA abandonó librw el 18/11/2026 porque su reconstrucción de RenderWare es idéntica a la del exe en Windows. Para Android esa reconstrucción no basta: su capa de dispositivo es D3D9, solo tiene 168 entradas validadas y depende de direcciones fijas. Datos medidos por ReSA con librw (`RutaExeIndependiente.md`):

- librw abre 15.331 de 15.356 DFF y 4.049 de 4.049 TXD de San Andreas, con 0 diferencias de geometría frente al RenderWare del exe;
- le faltan los plugins 2dfx, Breakable y material especular.

Recomendación:

- **librw con backend GLES3**, el mismo de re3 y reVC Android Evolved, con plugins de San Andreas registrados;
- los pipelines de SA (coches, piel, vegetación) se escriben tomando como especificación el código reconstruido de ReSA;
- openSA es la referencia de integración.

## 6. Licencias y redistribución

| Componente | Situación | Consecuencia |
| --- | --- | --- |
| GTA Reversed | Sin licencia explícita. Es código derivado de la ingeniería inversa del ejecutable de Rockstar. | No hay concesión de redistribución. Hay que conservar los créditos. |
| ReSA | Sin licencia explícita. Mismo origen. | Igual. Además, `DatosExe/Imagen/*.cpp` contiene **bytes copiados del ejecutable de Rockstar**. |
| SilentPatch | MIT | Redistribuible con el aviso |
| librw | MIT (aap/librw) | Redistribuible |
| Assets táctiles, lanzador y entrada de este proyecto | Propios | Redistribuibles |

Para cualquier APK que salga de esta máquina:

- **no se incluyen ni datos del juego ni bytes del exe**;
- si el motor sigue necesitando la imagen de datos o tablas extraídas, deben generarse en el dispositivo o en el equipo del usuario a partir de su copia legítima;
- la publicación de cualquier binario que contenga código de GTA Reversed o ReSA queda a decisión del usuario, que debe conocer que esos repos no conceden licencia.

## 7. Estrategia de actualización

- Fijar ReSA en `d9b2031e` y llevar los cambios propios del port como parches o en una rama propia sobre ese commit, en `engine/`, cuando empiece la integración.
- Revisar de vez en cuando los commits nuevos de ReSA y de GTA Reversed. Registrar cada cherry-pick con el hash de origen en `docs/ENGINE_COMPARISON.md`.
- Mantener una copia sin modificar en `upstream/` para comparar.

## 8. Siguiente paso propuesto

1. **Compilar el independiente de ReSA en Windows**, sin el exe del usuario, y ejecutarlo en ventana pequeña con la carpeta de datos de `Gta SA/`. Hay que comprobar cómo se crea el objetivo `gta_sa_standalone` con CMake.
   - Disponible en este equipo: Visual Studio 2026 Community (MSVC v18) con CMake 4.3.1, Python 3.14 y LLVM.
   - Falta Conan (`pip install conan`).
   - Valida que la base elegida funciona con estos datos antes de invertir en la migración a 64 bits.
2. Inventario automático de `StaticRef` y literales por clase (`tools/`), cruzado con `DatosExe/objetos.csv`, para planificar la eliminación de direcciones fijas por lotes (sección 34 de las instrucciones).
3. Revisar `gta-android/gta-reversed-android` y openSA.
