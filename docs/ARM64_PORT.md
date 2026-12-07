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

## 5. Datos por dirección: almacén `GuestData` (implementado y probado)

Mediciones previas:

- De los 3.377 accesos a datos por dirección, **3.374 apuntan al inicio de un objeto** de la tabla de ReSA. Ningún acceso de tipo puntero cae en un desplazamiento interior. No hace falta reescalar desplazamientos.
- Solo 39 de esas direcciones coinciden con objetos `DatosExe::*`, que son variables C++ propias. ReSA ya migró esas direcciones y el resto sigue leyendo la imagen.
- La tabla de objetos de ReSA tiene objetos anidados, como arrays con subobjetos, por ejemplo `0x8E4CC0` de 526 KB. Se fusionan en **1.917 regiones** disjuntas.

| Pieza | Función |
| --- | --- |
| [`tools/gen_guest_table.py`](../tools/gen_guest_table.py) | Genera `port/GuestDataTabla.inl`: `{dirección x86, tamaño x86, flags}` por región, ordenada y sin solapes (se comprueba en compilación). Lee el `gta_sa.exe` del usuario **solo para clasificar**; no copia bytes. |
| `port/GuestData.{h,cpp}` | Arena única de huecos de `max(2 × tamaño x86, 16)` bytes, alineados a 16, que cubre el crecimiento de los punteros. Búsqueda binaria sin bloqueo. Las direcciones que no están en la tabla van a un almacén auxiliar con mutex y quedan registradas. |
| `StaticRef<T>(addr)` (`Base.h`) | En Android de 64 bits llama a `GuestData::Resolver(addr, sizeof(T), alignof(T))`. En Windows no cambia. |
| `DATOSEXE_VISTA` (`DatosExe/Vista.h`) | En 64 bits, si el tipo de la vista es mayor que el objeto x86 (un puntero sobre `unsigned char[4]`), usa un almacén lateral asociado al objeto. Si cabe, se reinterpreta igual que en x86. |
| `GuestData::CargarImagen(ruta)` | Lee el PE del exe del usuario y copia los valores iniciales en la arena. Se puede llamar después de que el motor haya resuelto referencias, porque la arena no se mueve. |

Resultado con el `gta_sa.exe` del usuario, en x64 (MSVC) y compilado también para aarch64 (NDK) sin avisos:

| Medida | Valor |
| --- | ---: |
| Regiones | 1.917 (972 KB x86 en total; arena de 1,96 MB) |
| Con valor inicial no nulo | 426 |
| Inicializadas desde el exe | 388 (ninguna quedó a cero) |
| Con punteros del exe en el valor inicial (necesitan inicializador tipado) | 38 |
| Con accesos interiores y punteros (revisar layout a mano) | 7: `0x969084`, `0x96F050`, `0xA9AE00`, `0xB6EC5C`, `0xB6F028`, `0xBAF670`, `0xC17038` |
| Direcciones sin objeto en la tabla de ReSA | 3 (tamaño estimado) |

Pendiente:

- los 38 inicializadores tipados y la revisión de las 7 regiones;
- reescribir los 542 accesos crudos `*(T*)0x…` como `StaticRef`;
- revisar las 17 direcciones cercanas a diferencias entre el exe 1.0 y el Compact.

Alternativa descartada: reservar memoria en las direcciones bajas originales. En ARM64 los objetos con punteros cambian de tamaño y se pisarían entre sí. Esto ya ocurrió en ReSA con objetos de 4 bytes usados como estructuras, y lo corrigieron con `DATOSEXE_VISTA`.

## 6. RenderWare: núcleo de ReSA y driver GLES3 nuevo

Medido en `game_sa/RenderWare`: 55.267 líneas.

- El núcleo (`rwplcore`, `rphanim`, `rtanim`, `rpuvanim`, `rtdict`, `rwtexdict`, `rtbmp` y `rtpng`) no tiene referencias a D3D9.
- `rwcore.cpp`, de 14.905 líneas, mezcla el núcleo con el driver D3D9 (1.123 referencias).
- También usan D3D9 `rpworld` (161), `rpmatfx` (117), `rpskin` (58) y los `D3D9Raster*`.

Decisión: **conservar el núcleo RenderWare de ReSA**, que tiene la misma estructura que el RenderWare del exe y que el código del juego usa campo a campo. Esto cambia la recomendación de [ENGINE_COMPARISON.md](ENGINE_COMPARISON.md) («librw con plugins de SA»). Con librw puro habría que adaptar a la estructura de librw todos los accesos del juego a los campos de RenderWare, como hizo re3 con `fakerw`, pero sobre unas 3 veces más código.

Para el render (decisión del 07/12/2026), en vez de reescribir el driver D3D9 de RenderWare se **emula Direct3D 9 sobre OpenGL ES 3**. Así compilan sin cambios para Android:
- el driver D3D9 que ReSA revirtió del exe;
- `D3D9Raster*`;
- las tuberías propias del juego (`CustomBuilding*`, `CustomCarEnvMap`);
- `Gamma`, `Sprite*`, `Clouds` y los demás usuarios de D3D9.

El juego usa unos 60 métodos de D3D9. La emulación tiene que resolver:
- la función fija en GLSL;
- los formatos de D3D9, con DXT;
- `Lock`/`Unlock` con copias en CPU;
- el paso de bytecode `vs`/`ps` a GLSL, para los shaders que el juego ensambla.

El backend `gl3` de librw (MIT) sirve de referencia para la función fija y los formatos. Detalles en «Render: Direct3D 9 sobre GLES3» (sección 8).

## 7. Cambios ya hechos en `android-port`

| Archivo | Cambio | Efecto en Windows |
| --- | --- | --- |
| `source/port/win32_compat.h` (nuevo) | Tipos de Win32 y palabras clave de MSVC; incluye `win32_api.h` (sección 8, «Capa de plataforma») | Ninguno (`#ifndef _WIN32`) |
| `source/port/d3d9_types.h` (nuevo) | Tipos D3D9 **opacos** para que las cabeceras de RenderWare se analicen; es transitorio | Ninguno |
| `app/platform/win/winincl.h` | Fuera de Windows incluye `port/win32_compat.h` | Ninguno |
| `StdInc.h`, `RenderWare/rw/skeleton.h`, `rtfsyst.h` | `Windows.h` y `d3d9.h` solo con `_WIN32` | Ninguno |
| `Base.h` | `VALIDATE_SIZE` y `VALIDATE_OFFSET` vacíos en Android de 64 bits; nueva `VALIDATE_FORMAT_SIZE` para formatos de archivo | Ninguno |
| `reversiblehooks/ReversibleHooks.h` | Con `NOTSA_PORT_ANDROID`, las macros de instalación registran `{dirección, función}` en `port/GuestCode` y no parchean nada | Ninguno |
| `HookSystem.h` | Parches de memoria solo con `_WIN32` | Ninguno |
| 32 archivos | `operator new(unsigned/uint32 …)` pasa a `size_t` (37 sitios); `extern alignas(N)` pasa a `alignas(N) extern` (15 sitios) | Ninguno: en x86 `size_t` es `unsigned int` |
| `port/win32_compat.h` (ampliado) | `strcpy_s`, `strcat_s`, `strncpy_s`, `sprintf_s` y `vsprintf_s` como funciones, con sus formas de plantilla sobre arrays. Tipos `OVERLAPPED`, `CONDITION_VARIABLE`, `SRWLOCK`, `DIJOYSTATE2` y `DIMOUSESTATE2`, e interfaces DirectInput opacas | Ninguno |
| `port/com_compat.h` (nuevo) | `IUnknown`/`IStream` como clases abstractas puras para `CAEDataStream`; sin runtime COM | Ninguno |
| `port/cxx_compat.h` (nuevo) | `std::views::enumerate` sobre `zip(iota, r)` para la libc++ del NDK; `notsa::port::Dependent<T, …>` para retrasar tipos incompletos en plantillas | Ninguno |
| `port/GuestData.*`, `Base.h` (`StaticRef`, nuevo `StaticPtr`), `DatosExe/Vista.h` | Sección 5 | Ninguno |
| `port/GuestCode.*` | Mapa «dirección de función del exe → función C++» para traducir punteros a función de los datos iniciales | Ninguno |
| `port/GuestDataInit.cpp` | Inicializadores tipados (tabla de trucos, nombres de secciones de tiendas) | No se compila en Windows |
| 75 archivos (`tools/rewrite_raw_derefs.py`) | 402 accesos `reinterpret_cast<T*>(0x…)` y `(T*)0x…` a datos del exe pasan a `StaticPtr<T>(0x…)`; los 3 de `CPlayerInfo` con paso x86, a `CWorld::Players[i].m_pPed` | Ninguno: en x86 `StaticPtr` es el mismo `reinterpret_cast` |
| `port/ExeCrtPortable.cpp`, `port/msvc_crt.*`, `port/intrin_compat.h` | Sección 8 | Ninguno (`msvc_crt` se prueba en Windows contra MSVC) |
| 22 `static_assert` de `Crt/*.h`, `StaticInit.cpp` y `LibJpegCompress.h` | Condicionados a `!NOTSA_PORT_ANDROID` | Ninguno |
| `Cheat.cpp`, `Clouds.h`, `TaskComplexSeekEntity.h`, `OALBase.h`, `Gamma.*` | Registro de trucos en `GuestCode`; estático fuera de la clase; `new (this)`; asignador del vector; `gamma` → `gGamma` | Ninguno en comportamiento |
| `Core/Pool.h` | `swap` usaba un miembro inexistente (`m_FirstFreeSlot`), que MSVC no detecta porque no instancia la plantilla; `GetIndex` devuelve `int32` | Corrige un error latente |
| `Core/PtrList*.h`, `Animation/AnimBlendAssociation.h` | Tipos incompletos en plantillas mediante `Dependent`; `using Base::Base` para heredar constructores | Ninguno |
| `Core/QuadTreeNode.h` | Llamada explícita al constructor (extensión de MSVC) sustituida por `new (this)` | Ninguno |
| `Collision.h`, `WaterLevel.h`, `AEVehicleAudioEntity.h` | Miembros estáticos de tipos anidados con inicializadores por defecto, definidos fuera de la clase | Ninguno |
| `Ped.h`, `Vehicle.h`, `Weapon.h`, `eCarWheel.h`, `TaskSimpleBeHit.h` | `enum` declarados por adelantado con tipo subyacente `int`, el mismo que usa MSVC | Ninguno |
| `common.h`, `Queue.h`, `GangInfo.h`, `rpskin.h`, `AEDataStream.h` | `GetACP` sustituido por la constante 1252; `LocalAlloc` por `calloc`; `std::max<size_t>`; aserción x86 condicionada; `objidl.h` solo en Windows | Ninguno |

## 8. Censo de errores en `game_sa/` (03/12/2026)

`tools/arm64_probe.py` (censo completo, 1.126 archivos) y `tools/arm64_reprobe.py` (repite solo los que fallaban). Es análisis sintáctico y semántico con clang (`-fsyntax-only`), sin generar código.

| Momento | Archivos sin errores |
| --- | ---: |
| Primer censo completo | 822 / 1.126 (73 %) |
| Tras CRT portable, `intrin_compat`, `sscanf_s` y correcciones de plantillas | 917 / 1.126 (81 %) |
| Tras desplazamientos x86, vtables del exe y asserts x86 | 934 / 1.126 (83 %) |
| Tras `win32_api`, `oswrapper_posix`, CdStream y correcciones de ABI (04/12/2026) | 1.042 / 1.126 (93 %) |
| Tras el audio (DirectSound portable, mezclador, AAudio) y `FindFirstFileA` (04/12/2026) | 1.074 / 1.126 (95 %). En `Audio/` solo fallan los 5 archivos que se excluyen (WMA, Media Foundation, OpenAL) |

Ya resuelto y probado:

- **CRT del exe** (`ExeCrt::*`, 40 funciones usadas por el juego) en `port/ExeCrtPortable.cpp`. `Rand`/`Srand` reproducen el generador de MSVC con semilla por hilo.
- **CRT seguro de MSVC** (`port/msvc_crt.*`): `sscanf_s` propio, que consume y respeta los tamaños de `%s`, `%c` y `%[`, `strtok_s`, `_strlwr`, `_memicmp`, `memcpy_s`, `wcscpy_s`, y `MultiByteToWideChar`/`WideCharToMultiByte` para UTF-8 y Windows-1252. **26 casos comparados con las funciones reales de MSVC y Win32: idénticos**, incluido el comportamiento de MSVC cuando el texto no cabe (deja el buffer vacío y detiene la lectura).
- **Contenedores de ABI x86** (`__movsd`, `__readfsdword`…) en `port/intrin_compat.h`.
- Errores reales de ReSA que MSVC no detecta: `HeapPtrArray` con asignador de `T` en vez de `unique_ptr<T>`; la variable global `gamma`, que choca con `gamma()` de `<math.h>` y pasa a llamarse `gGamma`.

Frentes abiertos, de mayor a menor:

| Frente | Medida | Solución |
| --- | --- | --- |
| **Campos leídos por desplazamiento x86** | ~873 accesos `raw + 0x…` en 168 archivos, protegidos por 710 `static_assert(offsetof…)`, más ~250 `StaticRef` a campos interiores (`CCamera`, `CMenuManager`, `RsGlobal`, `CScene`…) | Herramienta que traduce «objeto + desplazamiento x86» al nombre del campo, a partir del layout x86 que vuelca clang (`-fdump-record-layouts`). Ya extrae el de `CCamera` |
| API de Win32 en el juego | Resuelto con `port/win32_api` y `oswrapper_posix`. Quedan `GetKeyState`, `ClientToScreen`, `LoadLibraryA` y `joyGetDevCaps`: son entrada y ventana | SDL3 |
| Punteros guardados en enteros de 32 bits | `std::bit_cast` entre puntero y `uint32`, lambdas que devuelven `size_t` y `unsigned` | Revisión caso a caso |
| Audio | Resuelto: DirectSound sobre un mezclador propio con salida AAudio (ver «Audio» más abajo). Quedan fuera del build los decoders de Windows Media y Media Foundation, y `OAL*` | — |
| Render | Estados D3D9 en pipelines (`D3DRS_*`) y `RenderWare/` (24 de 36) | Driver GLES3 (sección 6) |
| Precisión x87 | Compila: la palabra de control se emula sobre `<cfenv>` | Comparar resultados con x86 en pruebas |
| Entrada | Resuelto: mando virtual por el camino XInput del juego (ver «Entrada» más abajo) | — |
| Excepciones SEH | `EXCEPTION_DISPOSITION` en contenedores de ABI | Excluir esos contenedores del build de Android |

### Tamaños medidos con el compilador

[`tools/staticref_sizes.py`](../tools/staticref_sizes.py) copia el árbol a `.build/`, sustituye cada `StaticRef<T>(0xADDR)` y `StaticPtr<T>(0xADDR)` literal por una sonda que provoca un diagnóstico con `sizeof(T)` y `alignof(T)`, y compila para `i686-pc-windows-msvc` (con las cabeceras de MSVC) y para aarch64. Resultado: **1.903 direcciones medidas, 348 con tamaño distinto en ARM64**.

Con esas medidas, `gen_guest_table.py` corrige la extensión de las regiones. La tabla de ReSA tenía tamaños de acceso: `CWorld::Players` figuraba con 4 bytes y mide 800. El resultado son 1.877 regiones y 330 con layout distinto en ARM64. De esas, 20 se acceden por desplazamientos interiores y hay que reescribirlas con nombres de campo; 3 son de D3D9 y se sustituyen.

Archivos que **no** formarán parte del build de Android, porque se sustituyen:

- `app/platform/win/*` (ventana, D3D9, DirectInput);
- `game_sa/Crt/*` (CRT del exe), `DatosExe/Imagen/*` y `DatosExe/Verif*`;
- `RenderWare/D3D9*` y la parte D3D9 de `rwcore`;
- `Audio/Loaders/MfPcmReader` (Media Foundation), `Audio/Loaders/AEWMADecoder` (Windows Media), `Audio/OpenAL/*` (no se usa: el audio va por `port/audio`), `oswrapper_win`, `toolsmenu` (ImGui de depuración) y `PluginBase`.

### Desplazamientos x86 crudos → campos

ReSA lee campos con números x86 (`*reinterpret_cast<int32*>(raw + 0x474)`, con `raw = reinterpret_cast<uint8*>(ped)`). En ARM64 esos números apuntan a otro sitio. Hay tres herramientas:

- [`tools/field_offsets.py`](../tools/field_offsets.py) localiza cada `reinterpret_cast<T*>(BASE + N)` y busca de dónde sale `BASE`. Después compila una copia del árbol para x86 con una sonda que hace que clang nombre el tipo del objeto, y vuelca los layouts de cada unidad. El resultado queda en `.build/field-offsets/accesos.csv`. Los tipos se guardan en caché, y con `--reusar` no se recompila.
- [`tools/record_layouts.py`](../tools/record_layouts.py) resuelve cada desplazamiento a una expresión `offsetof` portable. Cubre:
  - elementos de `std::array` (`offsetof(T, a) + i * sizeof(E) + offsetof(E, b)`);
  - uniones y structs anónimos;
  - bloques de campos de bits, anclados al final del miembro anterior;
  - bytes interiores de escalares sin punteros.
- [`tools/apply_field_offsets.py`](../tools/apply_field_offsets.py) aplica solo los accesos seguros. El resto queda en `.build/field-offsets/pendientes.csv` con su motivo.
- [`tools/derived_candidates.py`](../tools/derived_candidates.py) trata los campos de una clase hija leídos con un puntero a la base (`CEntity + 0x44`). Lista las clases derivadas en las que el desplazamiento cae en un campo compatible. Si todas comparten el campo de una clase común, usa esa (`CPhysical::m_vecMoveSpeed`).
- [`tools/derived_decisions.py`](../tools/derived_decisions.py) recoge los casos ambiguos decididos a mano por el contexto (`subtype == 10` → `CBmx`, `::new CHeli` → `CHeli`…), con el motivo de cada uno.
- [`tools/verify_private_fields.py`](../tools/verify_private_fields.py) verifica en x86 los campos privados (ver abajo).

Cada acceso queda como `raw + NOTSA_CAMPO(0x474, offsetof(...))` ([`port/CampoX86.h`](../engine/resa/source/port/CampoX86.h)). En Windows, la macro comprueba en compilación que la expresión vale exactamente el número original, así que el exe no puede cambiar. En Android vale la expresión.

La comprobación de x86 valida el **número**, no la **clase**. Si se elige una clase hija equivocada, el número coincide igual. Por eso:
- el origen de cada `BASE` debe estar en el mismo ámbito de llaves que el acceso;
- cada ejecución vuelve a sondear los `NOTSA_CAMPO` ya escritos y comprueba que su tipo coincide con el sondeado (`.build/field-offsets/verificacion.csv`).

Esa verificación encontró 6 sustituciones con el tipo de una variable homónima de otra función, y se revirtieron.

**Campos privados o protegidos.** `offsetof` no puede nombrarlos desde fuera de la clase, así que se usa `NOTSA_CAMPO_PRIV`:
- **MSVC:** vale el número original.
- **Builds de clang con `-Xclang -fno-access-control` y `NOTSA_SIN_CONTROL_ACCESO`** (Android y la verificación x86): se comporta como `NOTSA_CAMPO`. Esa opción solo quita la comprobación de acceso; no cambia layouts ni código.
- **Verificación:** `verify_private_fields.py` compila para `i686-pc-windows-msvc` con las cabeceras de MSVC y `_CRT_USE_BUILTIN_OFFSETOF`.

**Punteros puestos a cero como enteros.** `*reinterpret_cast<uint32*>(raw + N) = 0;` sobre un campo puntero pasa a `*reinterpret_cast<void**>(raw + NOTSA_CAMPO(...)) = nullptr;`. En x86 son los mismos 4 bytes; en ARM64 se borra el puntero entero.

**Recorridos con paso x86.** `nodos + i * 0x1C` pasa a `nodos + i * NOTSA_TAM(0x1C, sizeof(CPathNode))`. `NOTSA_TAM` es igual que `NOTSA_CAMPO`: se comprueba en x86 y en Android usa el `sizeof` real. Ya están hechos:
- 13 recorridos de `CPathNode`, en las lambdas `nodeAt` de `CarCtrl.cpp` y en `InteriorGroup_c.cpp`;
- 7 de las armas del peatón: `ped + 0x5A0 + ranura * 0x1C` pasa a `m_aWeapons + ranura * sizeof(CWeapon)`. `CWeapon` contiene un puntero, así que en ARM64 crece.

**Direcciones fijas con paso.** `StaticRef<T>(0xDIR + i * paso)` resuelve en GuestData solo la dirección del inicio. Si la región cambia de layout en ARM64 (bandera `F_LAYOUT`), el elemento `i` cae fuera de su sitio. `tools/strided_regions.py` los busca. Los 21 accesos encontrados se reescribieron con nombres C++ y conservan la dirección x86 en un comentario:

| Antes | Ahora |
|---|---|
| `0x8E4CD0 + modelo * 20` (7 sitios) y `0x961ADC + 20 * bloque` | `CStreaming::ms_aInfoForModel[...].m_LoadState`, con `IFPToModelId` para el bloque de animación |
| `0xB6F19C`, `0xB6F1C4` y `0xB6F250` + cámara activa × `0x238` | `TheCamera.m_aCams[m_nActiveCam]`, con sus campos `m_bLooking*`, `m_nDirectionWasLooking` y `m_fFOV` |
| `0xB7CE50`, `0xB7CE54`, `0xB7CE7C` y `0xB7CEE7` + jugador × 400 | `CWorld::Players[i]`, con sus campos `m_nMoney`, `m_nDisplayMoney`, `m_nLastTimeEnergyLost` y `m_nMaxHealth` |
| `0xA9B0C8 + modelo * 4`, más `+0x40` y `+0x44` | `CModelInfo::ms_modelInfoPtrs[...]`, con sus campos `m_fWheelSizeFront` y `m_fWheelSizeRear` |
| `0x96F854 + área * 4`, más nodo × `0x1C` + 8 | `&ThePaths.m_pPathNodes[área][nodo]` + `NOTSA_CAMPO(8, offsetof(CPathNode, m_vPos))` |
| `0xBB3D9C + i` | `g_interiorMan.m_InteriorPedsAliveState[i]`, con `friend InteriorGroup_c`, que no cambia el layout |

**Orígenes que la herramienta reconoce:**
- `reinterpret_cast` y `static_cast` a bytes;
- `operator new(sizeof(T))`, que da `T` sin sonda;
- reglas de texto: un recorrido `NOTSA_TAM(…, sizeof(T))` o `ThePaths.m_pPathNodes` dan su tipo, y una lambda local cuyo cuerpo cumple una de esas reglas da el mismo tipo.

Los envoltorios de un solo miembro privado (`FixedFloat::value`, `EntityRef::m_Ptr`) se nombran por su contenedor.

**Plantillas.** En el volcado de clang, la línea raíz de una plantilla acaba en `>` (`class CPool<class TxdDef>`). El analizador de `tools/record_layouts.py` la descartaba, así que ningún campo de una plantilla se resolvía. Ya está corregido. Además, `CPool<A, A>`, que la sonda escribe con el argumento por defecto, se busca como `CPool<A>`. `tools/reresolve_pending.py` vuelve a resolver los pendientes con los volcados guardados, sin sondas nuevas. Resultado: 51 accesos más, sobre todo de los pools de texturas, colisiones, IPL y entradas/salidas, con `NOTSA_CAMPO_PRIV` porque sus campos son privados. Las escrituras de `m_Capacity` pasan a `size_t`: en x86 es el mismo tamaño y en ARM64 se escriben los 8 bytes.

Resultado (04/12/2026):
- **643 usos de las macros**: 513 `NOTSA_CAMPO` (32 de ellos, punteros a cero), 111 `NOTSA_CAMPO_PRIV` y 19 `NOTSA_TAM`. Unos pocos se escribieron a mano.
- El build de Windows compila con todas las comprobaciones.
- La reverificación de tipos no encuentra ningún error: en los 51 casos de clase hija, la clase escrita deriva de la sondeada.

Pendientes:

| Motivo | Accesos | Qué falta |
|---|---|---|
| Sin tipo | ~318 | ~150 son de RenderWare: los datos de plugin usan desplazamientos de registro calculados en ejecución más constantes x86, y se tratarán al separar `rwcore`. El resto son pools, paquetes serializados (estos no cambian) y nodos de listas |
| Sin resolver | ~217 | Clases hijas sin contexto decidible: el audio de motor en `0x9C4`, `0x988` y `0x5A4`, y tareas con el campo en varias clases hijas. Además, los recorridos con paso x86 variable (`base + i * 0x6C`) |
| Puntero leído como entero de 32 bits | 9 | Corrección a mano |
| Acceso parcial a un campo | 12 | Revisión a mano |

### Vtables del exe escritas en objetos

ReSA reproduce byte a byte constructores, destructores y `Clone()` del exe, y eso incluye escribir en el objeto la dirección de la vtable del exe: `*reinterpret_cast<uint32*>(obj) = 0x85ADC0;`. En x86 funciona porque el exe está cargado. En ARM64 esa dirección no es código: la primera llamada virtual al objeto rompería el juego. No es solo código de hooks: 171 de las escrituras están en funciones nativas que el motor llama directamente, como `CEventDeath::Clone()`.

`NOTSA_VTABLE_EXE(0x85ADC0, obj)` (`port/VtableExe.h`):
- en Windows es exactamente la escritura original de 4 bytes;
- en Android escribe el vptr nativo de la clase.

La tabla `port/VtableExeTabla.inl` relaciona cada vtable del exe con el símbolo Itanium de su clase (`_ZTV11CEventDeath`). El vptr está en el símbolo más 2 punteros, y el enlazador resuelve la dirección.

`tools/exe_vtables.py` genera la tabla y reescribe los sitios. La clase sale de `RH_ScopedVirtualClass(clase, 0x…, n)` de ReSA, también cuando la dirección es una constante con nombre, y de 35 casos revisados a mano.

Resultado:
- 500 escrituras reescritas, sobre 265 vtables.
- 263 vtables tienen clase nativa.
- Las 2 restantes son bases abstractas que solo existen en el exe: la base de `FxInterpInfo` y la de `CWinsockLink`. En Android el objeto conserva su vptr, y la primera vez se avisa en el log.

`tools/verify_vtable_symbols.py` compila para aarch64 las unidades implicadas y comprueba con `llvm-nm` que cada símbolo `_ZTV` existe.

Resultado (04/12/2026): 220 de los 263 símbolos aparecen en los objetos aarch64, así que la derivación del nombre es correcta. Los 43 restantes se dividen en dos grupos:
- La mayoría pertenecen a unidades que todavía no compilan en aarch64 (audio, `CPlane`, `CObject`, `CPlayerPed`, `CCamera`…). Se emitirán cuando compilen.
- Unos pocos son clases sin función virtual propia que el código nativo nunca construye, como `CDummyPed`. Su vtable no se emite en ninguna unidad, y el enlace de Android lo señalará. La corrección es darles una función clave fuera de línea, por ejemplo el destructor virtual en su `.cpp`: el layout x86 no cambia.

Quedan fuera, para la capa de plataforma:
- la `std::exception` de la CRT del exe (`0x887D..`);
- el desenrollado SEH de `CEventScriptCommand`;
- la tabla de mensajes de libjpeg.

### Capa de plataforma y correcciones de ABI (04/12/2026)

Criterio:
- **Se emulan sobre POSIX** las utilidades de Win32 y la E/S de archivos síncrona.
- **Se sustituyen** los subsistemas, no se emulan: ventana, D3D9, DirectSound, DirectInput y SEH.

| Pieza | Qué hace |
| --- | --- |
| `port/win32_api.*` (nuevo) | Funciones de Win32 sobre POSIX, con el comportamiento observable de Win32: `GetLastError`, entorno, relojes (`GetTickCount`, `QueryPerformanceCounter` en ns), `GetLocalTime`, `Sleep`, `lstr*`, `LocalAlloc`/`LocalFree`, `GetDiskFreeSpaceA`, `GetCommandLineA`, el sistema de medida de `GetLocaleInfoA` y la E/S de archivos por `HANDLE` (`CreateFileA`, `ReadFile`/`WriteFile`, `SetFilePointer`, `GetFileSize(Ex)`, `MoveFileExA`, `FILE_APPEND_DATA`…). Una lectura con `OVERLAPPED` se completa en el acto con `pread`, y `GetOverlappedResult` devuelve su resultado |
| `port/RutaPortable.*` (nuevo) | `ResolverRuta`: convierte `\` en `/` y resuelve cada componente sin distinguir mayúsculas, con caché. La usan `CreateFileA`, `CFileMgr::OpenFile` y `chdir`, y `oswrapper` |
| `oswrapper/oswrapper_posix.cpp` (nuevo) | La interfaz `oswrapper` de ReSA con la biblioteca estándar: semáforo con contador y máximo, mutex recursivo, hilos que pueden arrancar suspendidos, archivos con `FILE*` |
| `CdStreamInfo.cpp` | Android usa los semáforos y el hilo de `oswrapper`, y `std::mutex` para el arreglo de SilentPatch. El protocolo (`bLocked`, `nSectorsToRead`, cola) no cambia |
| `FileMgr.cpp` | En Android, `getcwd`/`chdir` y `fopen` pasan por `ResolverRuta`. Las carpetas de usuario (`GTA San Andreas User Files`, `Gallery`, `User Tracks`) se crean junto a los datos o en `SaveDirectoryPath` |
| `port/msvc_crt.*` | `_control87`, `__control87_2`, `_statusfp(2)` y `_clearfp` sobre `<cfenv>`. El redondeo y las banderas de excepción se traducen. La precisión de 64 bits no existe en ARM64: se recuerda por hilo para devolver lo que se puso. Con esto compila `X87Math.cpp` |
| `tools/x86_asserts.py` (nuevo) | Pasa a `NOTSA_STATIC_ASSERT_X86` los `static_assert` que solo comparan `offsetof`/`sizeof`/`alignof` con números y fallan en aarch64. En x86 siguen comprobándose. 466 cambiados |
| `DecisionMakerTypes.cpp` | Versión nativa para Android con la misma lógica. La de Windows emula registros, SEH y direcciones del exe. Las banderas de grupo (`0xC0AFE0`) y la instancia (`0xC0B030`) solo las usa este archivo y pasan a ser estáticas propias |
| `TaskInteriorSitInChair.*` | Los 36 bytes opacos pasan a campos reales con el mismo layout x86, comprobado con `NOTSA_STATIC_ASSERT_X86`. Antes el puntero a la silla se guardaba en 32 bits. Los nombres de los argumentos del constructor estaban cruzados (+8 es la duración, +0xC la silla); el orden del exe no cambia |
| `General.cpp` | `GetRandomNumber` usa en Android el generador de MSVC (`ExeCrt::Rand`): en Android `RAND_MAX` no es 0x7FFF |
| `MemoryHeap.h`, `HeapBlockDesc.h` | En Android la cabecera de bloque mide 32 bytes y la alineación es 32, para que los bloques queden alineados a 16 |
| `ReplayBlockType.h`, `rwplcore.cpp` | La matriz de la repetición se guarda en bytes con el tamaño x86 (`0x48`). La copia de `RwGlobals` usa `sizeof` |
| `FixedFloat.hpp` | Si el valor no cabe en el entero, se convierte pasando por 32 bits, como `cvttss2si` en x86, en vez de ser comportamiento indefinido. Afecta a `IntensityMult` en `Coronas.cpp`: 200 × 256 → `0xC800` |
| Varios | Punteros a método con `std::bit_cast` (16 bytes en ARM64) sustituidos por funciones libres. Enteros guardados en `void*` y viceversa pasan por `uintptr_t`. `&Save` y `&CreateSubTask` se califican con la clase, que es lo que MSVC resolvía. Las funciones pasadas como `void*` llevan `reinterpret_cast`. Además: `std::shift_right` en vez de `ranges::shift_right`, `RWRSTATE` con cast de C y constantes `D3DRS_*` en `d3d9_types.h` |

Nada de esto cambia el comportamiento en Windows. Los arreglos de tipos son equivalentes en x86, porque allí `size_t` es `unsigned int` y los punteros miden 4 bytes. Se valida con el build de Windows y sus comprobaciones.

### Audio: DirectSound sobre un mezclador propio (04/12/2026)

Los canales del motor (`CAEStaticChannel`, `CAEStreamingChannel`, `CAEAudioHardware`, `AESmoothFadeThread`) dependen de la semántica de los buffers de DirectSound: anillos con `Lock`/`Unlock`, cursor de reproducción, volumen en centésimas de dB, frecuencia por buffer, posición 3D y ecualizador. Reescribirlos sobre OpenAL cambiaría el audio del juego. Por eso se conservan y, en Android, debajo hay una implementación propia de **solo los métodos de DirectSound que usa el motor**:

| Pieza | Qué hace |
| --- | --- |
| `port/dsound_compat.h` | Tipos, constantes, GUID e interfaces de DirectSound como clases abstractas (sin COM). Las cabeceras de audio la incluyen en Android en lugar de `dsound.h` |
| `port/audio/MezcladorSoft.*` | Mezclador independiente de la plataforma. Cada voz es un buffer PCM de 8 o 16 bits, mono o estéreo, en anillo. Remuestreo lineal con el cursor en aritmética racional exacta (sin deriva). Volumen en centésimas de dB (`-10000` = silencio). Panorámica de `SetPan` o, en voces 3D, por la dirección respecto al oyente. Ecualizadores paramétricos en serie (biquad de pico RBJ) con los parámetros de `DSFXParamEq` |
| `port/audio/DirectSoundPortable.cpp` | `DirectSoundCreate8` y los objetos: dispositivo único, buffer primario con oyente 3D, buffers secundarios con buffer 3D, `SetFX`/`GetObjectInPath` y `IDirectSoundFXParamEq`. `Lock` devuelve dos segmentos al dar la vuelta. Un buffer sin bucle se para al final y su cursor vuelve a 0. Las posiciones `DS3D_DEFERRED` se aplican en `CommitDeferredSettings`. `GetCaps` declara 0 buffers 3D por hardware, así que el juego usa 48 canales por software. `IKsPropertySet` no existe, así que el juego queda sin EAX (`m_n3dEffectsQueryResult = 2`), como en un PC sin EAX |
| `port/audio/SalidaAudio.*` | Salida AAudio (NDK, API 26): flujo compartido de baja latencia, float estéreo, con callback que mezcla directamente. Si el dispositivo se desconecta, lo reabre. Sin AAudio (o en el host), una salida nula consume el audio al ritmo del reloj para que los cursores avancen |

Con el oyente del juego (frente `(0,1,0)`, arriba `(0,0,-1)`), la derecha es arriba × frente = `+x`. El juego pone la atenuación por distancia y el Doppler a 0 y calcula el volumen él mismo, así que el 3D se reduce a la panorámica.

Comprobado en el host con una prueba que renderiza a WAV: parada al final, cursor tras 0,1 s, panorámica 3D (derecha → canal izquierdo en silencio), −600 = mitad de amplitud, ecualizador ±15 dB y frecuencia doble. La primera versión acumulaba el cursor en coma flotante y daba 2.204 tramas en vez de 2.205; por eso pasó a aritmética racional.

Otros cambios del audio:
- `AEStaticChannel.cpp` y `AEAudioChannel.cpp`: la secuencia de liberación del destructor leía los punteros de los buffers en `+8`/`+0xC` como `uint32`. En Android usa los campos reales.
- `AEUserRadioTrackManager.cpp`: en Android no hay WMA, Media Foundation ni accesos directos `.lnk`. Es como un PC sin esos componentes: funcionan los OGG y WAV de «User Tracks». Las rutas de `std::filesystem` pasan por `wstring`.
- `port/win32_api`: `FindFirstFileA`/`FindNextFileA`/`FindClose` (con `opendir` y `fnmatch` sin distinguir mayúsculas), `GetFileAttributesA` y `TerminateThread`. `TerminateThread` devuelve `FALSE`: un hilo POSIX no se puede matar sin dejar cerrojos tomados.
- `port/com_compat.h`: `IID_IStream`, `STATFLAG_*`, `STGTY_STREAM`, `E_POINTER`, `E_INVALIDARG` y `CoInitialize`/`CoUninitialize` vacíos.

### Entrada y plataforma (04/12/2026)

**Decisión: Android no usa SDL3.** En ReSA, SDL3 es una capa sobre la ventana Win32 (`SDLWrapper` subclasifica el HWND). En Android añadiría su propia Activity y una dependencia grande. Touch Lab ya tiene el lado Java: Activity, superficie y motor táctil (`native/input`). La plataforma de Android será propia: Activity Java + EGL/GLES3 en nativo. `NOTSA_USE_SDL3` no se define en Android.

**Mandos.** El juego ya lee mandos XInput (`Pad.cpp`, `XInputPad`, añadido del proyecto). Ese camino fabrica el `DIJOYSTATE2` de un mando de PS2, restaura las asignaciones de fábrica si están en blanco, convierte Start en ESC y cambia solo el método de control a «mando». En Android se conserva entero:

| Pieza | Qué hace |
| --- | --- |
| `port/input/MandoVirtual.*` | Hasta 4 mandos con la forma de `XINPUT_GAMEPAD`. Cada uno combina varias fuentes: el mando físico de Android y los controles táctiles. Los botones se combinan con OR, los gatillos con el máximo y cada eje con el valor de mayor magnitud. Tiene un receptor de vibración |
| `port/win32_api` | `LoadLibraryA("xinput1_4.dll")` (y 1_3 y 9_1_0) devuelve un módulo integrado, como las DLL integradas de Wine. Su `XInputGetState` lee el mando virtual y su `XInputSetState` manda la vibración (`PadAnalog`) al receptor. El resto de DLL falla con `ERROR_MOD_NOT_FOUND`. `joyGetDevCapsA` devuelve `JOYERR_UNPLUGGED`, `GetKeyState` 0, y `ClientToScreen`/`SetCursorPos` no hacen nada (la superficie ocupa la pantalla) |
| `port/dinput_compat.h` | Tipos e interfaces de DirectInput que nombra el motor. No hay dispositivos: `PSGLOBAL(diMouse/diDevice1/diDevice2)` quedan a nulo y el juego toma la rama que ya tiene para eso |

Así `Pad.cpp`, `PadAnalog.cpp`, `ControllerConfigManager.cpp`, `PadDiagnostico.cpp` y `PadButtonIcons.cpp` compilan sin cambios de lógica.

### Build real del motor para Android (04/12/2026)

[`native/motor/CMakeLists.txt`](../native/motor/CMakeLists.txt) compila `engine/resa/source` como biblioteca estática `resa_motor` (arm64-v8a, API 26) con el CMake y el Ninja del SDK. Lo configura y lanza [`tools/motor_android.py`](../tools/motor_android.py), con prioridad baja y `ninja -k 0`, y deja los archivos que no compilan en `.build/motor-android/fallos.json`. A diferencia del censo (`-fsyntax-only`), genera código y cubre todo `source/`, no solo `game_sa/`.

Fuera del build de Android: `app/platform/win/`, `dllmain`, `PluginBase`, `game_sa/Crt/`, `ExeProtectionStub`, `DatosExe/Imagen` y `DatosExe/Verif*`, `Audio/OpenAL/`, `MfPcmReader`, `AEWMADecoder`, `oswrapper_win`, `toolsmenu/`, `reversiblehooks/` (en Android las macros `RH_` solo registran `GuestCode`) y `SDLWrapper`.

Ajustes para entrar en el build:
- `InjectHooksMain.cpp`: no registra las piezas excluidas ni parchea el exe (`HookInstall`). En Android se llama a `InjectHooksMain()`, que solo registra `GuestCode`.
- `app_debug.cpp`: registro en logcat (`android_sink`) y en archivo, sin el manejador de excepciones de Windows.
- `AutoSteal.cpp`: la prueba `--robar` parchea el Idle del exe. En Android son funciones vacías.
- `CommandLine.cpp`: un `'
'` escrito como byte CR dentro de las comillas (MSVC lo aceptaba).
- `Door.cpp`: `&Process` sin calificar dentro de la clase (extensión de MSVC). Pasa a `RH_ScopedInstall`.
- `MenuManager.cpp`: `_strdate_s`/`_strtime_s` en `port/msvc_crt`.

### Render: Direct3D 9 sobre GLES3 (07/12/2026)

El driver D3D9 de RenderWare revertido por ReSA, los rasters `D3D9Raster*` y las tuberías propias del juego hablan con Direct3D 9. Lo hacen por las interfaces (`dev->SetGammaRamp(...)`) o llamando por índice de la vtable (`ComCall<kSlot...>`). En Android se compilan **sin cambios** contra una cabecera propia y port/gles3 implementa las interfaces sobre OpenGL ES 3, como ya se hizo con DirectSound sobre AAudio.

- **Cabecera `port/cabeceras_sistema/d3d9.h`**:
  - Tipos, valores, `D3DCAPS9` (con asserts de tamaño y desplazamientos) e interfaces en el orden exacto de la vtable de d3d9.h.
  - Escrita desde la documentación pública, sin las cabeceras de Microsoft ni las de Wine.
  - La carpeta `port/cabeceras_sistema` solo está en las rutas de cabeceras del build de Android (`tools/arm64_probe.py` y, a través de él, `tools/motor_android.py`).
  - Allí están también `d3d9types.h`, `d3d9caps.h` y los envoltorios de `<xmmintrin.h>`, `<emmintrin.h>`, `<mmintrin.h>`, `<pmmintrin.h>` e `<intrin.h>`.
- **Ranuras de la vtable**: todos los `kSlot...` que usa ReSA coinciden con el orden de la cabecera (comprobados uno a uno). `IUnknown` no tiene destructor virtual, así que las ranuras empiezan como en COM. En AArch64, llamar a un método virtual por puntero de función con `this` como primer argumento sigue el ABI (x0).
- **Intrínsecos SSE**: [sse2neon](https://github.com/DLTcollab/sse2neon) (MIT, `port/terceros/sse2neon.h`) los traduce a NEON. Así compilan las variantes SSE de RenderWare y D3DX9. No se ejecutan, porque `__readeflags`, `__writeeflags` y `__cpuid` de `port/intrin_compat.h` dicen que no hay CPUID, y RenderWare elige las rutas genéricas.
- **D3DX9**: `d3dx9math` y `D3DX9Native*` entran en el build. El modo por defecto ya usa la matemática y el ensamblador de shaders propios, sin `d3dx9_43.dll`. El buffer `ID3DXBuffer` falso mantiene las ranuras 3 y 4 en ARM64.
- **Win32 que pide el driver**:
  - `GetClientRect`/`GetWindowRect` (tamaño de la superficie de EGL);
  - `GetWindowLongA`/`SetWindowLongA`, `GetMenu`, `AdjustWindowRectEx`, `SetWindowPos`, `ShowWindow` y `LoadLibraryExA`;
  - `_controlfp_s` con `_MCW_IC`/`_MCW_DN`.
- **`SilentPatchFixes`**: su diagnóstico temporal (registros de depuración x86 y VEH) es una función vacía en Android.

Piezas de `port/gles3` (todas compilan para ARM64; aún no se han ejecutado en un dispositivo):
- **`Direct3D9`**: `IDirect3D9` con un adaptador, el modo de la superficie de EGL, la comprobación de formatos y unas `D3DCAPS9` de HAL a la medida de lo emulado.
- **`Estado`**: tablas de estados de render, de etapas de textura y de muestreadores, con los valores por defecto de D3D9. Las traduce a GL solo al dibujar y solo si cambiaron: mezcla, profundidad y sesgo, plantilla de una y dos caras, cara oculta, máscara de color, recorte y muestreadores como objetos *sampler*. Lo que va a la función fija marca el programa para regenerarlo.
- **`Dispositivo`**: estado del contexto EGL (lo avisa la capa de plataforma), su generación (los recursos recrean sus objetos de GL al cambiar de contexto), la rampa de gamma y el enganche del `eglSwapBuffers`.
- **`Formatos`**: formatos de D3D9 a GL (ARGB a RGBA, 16 bits reordenados, A8/L8/A8L8 con *swizzle*, alfa = 1 al muestrear los formatos X) y descompresión de DXT1/3/5 en la CPU (casi ningún GPU de Android tiene S3TC).
- **`Recursos`**: `IDirect3DTexture9`, `IDirect3DCubeTexture9` e `IDirect3DSurface9`.
  - Cada textura guarda sus niveles en CPU, en el formato de D3D9. `LockRect` devuelve un puntero a esa copia, `UnlockRect` marca el nivel y la subida a GL ocurre al usarla.
  - Así se pueden crear texturas sin contexto, se recuperan solas al perderlo y un `LockRect` de lectura no tiene que leer del GPU, salvo en los destinos de render, que se leen con `glReadPixels`.
  - Las superficies de nivel cuentan referencias con su textura, como en D3D9.
  - Superficies sueltas: back buffer, destinos de render, superficies *offscreen* y z-buffers (renderbuffer `D24S8` o `D16`).
- **`Dispositivo9`**: `IDirect3DDevice9`.
  - Todo se dibuja en un framebuffer propio con la fila 0 arriba, como la memoria de D3D9. El sombreador invierte la Y, pasa la Z de `[0, w]` a `[-w, w]` y desplaza medio píxel (centros de píxel de D3D9). Por eso el sentido de las caras va invertido.
  - `Present` vuelca el back buffer a la pantalla con la rampa de gamma (tabla de 256 entradas) y llama a `eglSwapBuffers`.
  - Hechos: `Clear` (viewport y recorte, sin máscaras de escritura), `StretchRect` (`glBlitFramebuffer`), `ColorFill`, `UpdateSurface`, `UpdateTexture`, `GetRenderTargetData`, destinos múltiples y z-buffer.
  - `Draw*` y `Draw*UP`, con el desplazamiento de vértice base en los punteros de los atributos (GLES 3.0 no tiene `BaseVertex`).
- **`Buferes`**: búferes de vértices e índices con copia en CPU y subida del rango tocado; un `Lock` con `DISCARD` deja huérfano el almacén de GL. También declaraciones de vértices y su equivalente de cada FVF.
- **`FuncionFija`**: genera GLSL ES 3.00 para la tubería fija de D3D9, con un programa por combinación de estado.
  - Cubre transformación, luces direccionales, puntuales y de foco con las fuentes de color del material, especular y observador local, niebla lineal, exponencial y por alfa especular, generación y matrices de coordenadas de textura, y las 26 operaciones de etapa con `TEMP` y `CONSTANT`.
  - La prueba alfa compara con 8 bits, como el hardware.

**Shaders**: por ahora las caps dicen `VertexShaderVersion` y `PixelShaderVersion` 0.0 (`kConSombreadores` en `Direct3D9.h`). RenderWare elige entonces la función fija para todo: la piel se calcula en la CPU (ruta x87 revertida) y `rpmatfx` va en varias pasadas. El traductor de bytecode a GLSL pasa a ser una optimización. Con él se activarían la piel en el GPU (`vs_1_1` que ensambla `rpworld`) y los seis `ps_1_x` de `rpmatfx`.

La primera vía, descartada, consistía en separar el driver D3D9 con guardas y reescribirlo encima de GLES3, a partir de una interfaz de 157 funciones. Las herramientas [`tools/rw_separar_d3d9.py`](../tools/rw_separar_d3d9.py), [`tools/rw_quitar_guardas.py`](../tools/rw_quitar_guardas.py) y [`tools/gles3_interfaz.py`](../tools/gles3_interfaz.py) se conservan, pero ya no hay guardas en el motor.

### Primera biblioteca y primera prueba en el teléfono (07/12/2026)

`libresa.so` enlaza entera y el APK (`tools/build_juego.py`, 48 MB) se instala y arranca en un Redmi Note 8 (Adreno 610, GLES 3.2), con los datos en `/sdcard/reSA`. Para enlazar hizo falta lo siguiente:

- **Terceros en el build de Android.**
  - zlib 1.1.3, libpng 1.0.12 y libjpeg 6b salen de `engine/resa/libs`. El `/FI` de `pngwutil.c` pasa a ser `-include`.
  - ogg, vorbis, spdlog y libjpeg-turbo (API 8, la que usa `JPegCompress`) se compilan desde las fuentes que Conan ya tiene en caché. libjpeg-turbo va como `ExternalProject`, porque su CMake no admite `add_subdirectory`.
  - ImGui queda fuera.
- **Alias `/alternatename`.** En AArch64 un `float` vuelve en `s0` y un `double` en `d0`, así que el alias por nombre no vale. `port/NombresAlternativos.cpp` define funciones reales que llaman a las `…DblCpp`.
- **Constructores completos (C1) de clases abstractas.** El motor los llama a mano (`this->CEvent::CEvent()`) y clang solo emite C2. Se resuelven con `--defsym` C1=C2 en `native/motor/CMakeLists.txt`.
- **Vtables del exe sin clase nativa.** Algunas clases aún no declaran sus virtuales: `CTaskComplexWaitForPed`, asignadores de grupo, `CDummyPed`… Las referencias de `port/VtableExe.cpp` pasan a ser débiles y el juego avisa en logcat si se piden.
  - Pendiente: generar sus vtables nativas.
- **Cámara de RenderWare.** `_rwD3D9CameraClear` y `_rwD3D9CameraBeginUpdate` salen de `app/platform/win/WindowedMode.cpp`, compilado con `NOTSA_WINDOWED_MODE` y con `port/win32_ventana.h`, donde la superficie EGL hace de ventana. El parche de la vtable del dispositivo no se aplica en Android.
- **Sustitutos de Windows** (`app/platform/android/AndroidWin32.cpp`):
  - bucle de mensajes, ratón, gamma del escritorio y cursor;
  - `CMfPcmReader` sin Media Foundation;
  - `std::exception` del exe sobre el heap del sistema.

Fallos de arranque corregidos en el teléfono:

1. `ExeCrt::OperatorNew` portable llamaba a `::operator new`, que el motor redirige a `ExeCrt::OperatorNew`: recursión infinita al cargar la biblioteca. Ahora usa `malloc`.
2. Comprobaciones de bytes de código x86 al cargar (`X87Math.cpp`) y asserts de direcciones del exe (`CTheScripts::InjectHooks`): desactivados en Android.
3. `CMemoryMgr::MallocAlign` truncaba el puntero a 32 bits.
4. **Fallo del compilador.** El clang 21 del NDK 29 con `-std=c++23` lee mal una referencia global con inicializador dinámico definida en la misma unidad. En `int& r = f(); int g() { return r; }` carga el puntero como si fuera el valor; con C++20, o con el clang 19 del NDK 28, sale bien. El motor usa ese patrón en miles de sitios (`auto& x = StaticRef<…>(…)`), así que el motor se compila con el NDK 28 (`tools/motor_android.py`, `NDK_MOTOR`). Así fallaba el arranque del hilo de `CdStream`.
5. Accesos crudos `reinterpret_cast<T*>(kConstante)` a datos del exe → `StaticPtr` (`tools/rewrite_named_derefs.py`, 87 accesos). Los arrays (`*reinterpret_cast<T(*)[N]>(0x…)`) pasan a `*StaticPtr<T[N]>(0x…)`, y las llamadas a funciones del CRT del exe pasan a `FuncionExe`.
6. **RenderWare en 64 bits:**
   - listas libres, arenas de recursos y montón con `uintptr_t` (antes se truncaban a `RwUInt32`);
   - cabecera de bloque de 8 bytes en vez del `+8` x86;
   - tamaños con `sizeof` en vez de 0x24/0x3C (`RwStream`, `RwPluginRegEntry`, jerarquías y fotogramas de `RpHAnim`/`RpUVAnim`);
   - ordenación de registros (`_rwSortRecordsByKey`) con direcciones de 64 bits.
7. **Registros de plugins.** El exe los inicializa con el tamaño x86 del objeto (`RpGeometry` 0x60, `RwCamera` 0x184…), y los plugins se colocan a partir de ese tamaño.
   - `port/GuestDataInit.cpp` pone `sizeof` del tipo host en los 14 registros.
   - En Android `_rwPluginRegistryAddPlugin` reserva el doble del tamaño x86 del plugin, alineado a 8: cada campo de 4 bytes mide como mucho 8 en ARM64.
   - El módulo de matrices usa su struct tipado: antes mezclaba `+4`/`+8`/`+0xC` x86 con el struct.
8. **Memoria de RenderWare.** `psGetMemoryFunctions` devuelve en Android funciones nativas sobre `CMemoryMgr`; antes devolvía la tabla del exe, con punteros x86.
9. **El exe del usuario es el 1.0 EU, no el 1.0 US.** reSA registra las funciones con direcciones del 1.0 US. Los datos coinciden, pero en el bloque de RenderWare el código del EU está desplazado +0x40 (`D3D9System` 0x7F5F70 → 0x7F5FB0). `FuncionDelExe` (`GuestDataInit.cpp`) prueba la dirección tal cual y luego los desplazamientos conocidos al traducir punteros a funciones leídos de los datos del exe: `RwDevice` del driver (0x8E2498) y esquemas de `RpUVAnim` (0x8DED84 y 0x8DEDB4).
10. **Espejo de datos en `GuestData`.** La tabla medía algunos arrays como un solo elemento; por ejemplo, la lista de estados de render pendientes (0xC98B40) figuraba con 4 bytes, y al indexarla se pisaban objetos vecinos.
    - Ahora las secciones de datos del exe (0x858000–0xCB0000) tienen un espejo contiguo con las mismas distancias que en x86, relleno con los bytes iniciales de la imagen.
    - Van al espejo los escalares y arrays de escalares (`StaticRef` lo indica con un rasgo del tipo) y los structs que caben en su objeto x86.
    - Los objetos cuyo layout cambia en 64 bits (`F_LAYOUT`, `F_PUNTEROS` o tipo host mayor) siguen en la arena, con inicializador tipado.
    - Lo que no está en la tabla y no es escalar va al almacén auxiliar con el valor inicial del exe.

Estado al cierre del 07/12/2026: el arranque pasa `RwEngineInit`, el registro de plugins, `RwEngineOpen` (modo de vídeo 2340x1080x32, `CreateDevice` sobre GLES3, adaptador «Adreno (TM) 610») y llega a `RwEngineStart`.

## 9. Próximos pasos

1. Plataforma Android: Activity Java y EGL (sin SDL3), bucle del juego, JNI de los controles táctiles hacia `MandoVirtual` y biblioteca compartida con AAudio, GLESv3 y EGL. Hecho salvo el JNI táctil; sigue la depuración del arranque en el teléfono.
2. Probar la emulación de D3D9 en un dispositivo. Pendiente en ella: bloques de estado, consultas, *swap chains* adicionales, `D3DRS_VERTEXBLEND`/*tweening* (no anunciados en las caps) y el traductor de shaders (ver arriba).
3. Accesos pendientes de la tabla anterior e inicializadores tipados de `GuestData` (sección 5).
4. Decoder MP3 propio para «User Tracks» (en el PC lo hacía Media Foundation).
