# Estado de desarrollo

Touch Lab es una aplicación de validación del kit de entrada. El marcador interactivo, la cuadrícula, los pictogramas y los perfiles son propios. Las acciones semánticas y las condiciones de disponibilidad sirven como contrato para integrar el kit en un juego original.

| Componente | Entrega |
| --- | --- |
| Auditoría | Inventario de acciones, comportamientos, iconos, perfiles y capacidades. |
| Recursos táctiles | SVG editables, PNG con alfa, atlas, temas, layout y previews por perfil. |
| Entrada | C++20 portable, punteros independientes, cámara por deltas, ejes, repetición y cancelación. |
| Laboratorio | Render Canvas, JNI ARM64, perfiles contextuales de prueba y movimiento de un marcador. |
| Editor | Arrastre, tamaño, espejado, restauración, estilo y visibilidad por control, ajustes de ejes y perfiles JSON mediante SAF. |
| Mandos | Lectura del stick izquierdo y botón A mediante las APIs Android. |
| Distribución | APK debug 0.2.0 firmada localmente y APK release sin firma con verificaciones de alineación. La prueba en teléfono corresponde a 0.1.0. |

La copia local ubicada en `Gta SA/GTA San Andreas/` se identificó por su estructura de directorios. Está excluida mediante `.gitignore`. El laboratorio se construye con archivos del kit y se limita a probar entrada. La entrega no contiene un motor, una campaña ni una adaptación de ese juego.

## Hito 2: auditoría de motores (03/12/2026)

| Tarea | Resultado |
| --- | --- |
| Auditoría del exe | `gta_sa.exe` de 14.405.632 B, 1.0 con **SecuROM** y código cifrado. No es el Compact que exigen GTA Reversed y ReSA. Los datos (`anim`, `audio`, `data`, `models`, `movies`, `text`) están completos. Véase [GAME_BINARY_AUDIT.md](GAME_BINARY_AUDIT.md). |
| Clones | `upstream/gta-reversed` @ `7beed6d0` y `upstream/resa` @ `d9b2031e` (parcial, sin `reversing/`). |
| Comparación | Véase [ENGINE_COMPARISON.md](ENGINE_COMPARISON.md). |
| Base elegida | **ReSA**: único con ejecutable independiente medido; RenderWare en C++; 34 `plugin::Call` frente a 554. GTA Reversed queda como fuente de cherry-picks (420 commits posteriores a la importación). |
| Compilación en Windows | No realizada. El modo ASI necesita el exe Compact, que no está disponible. El independiente de ReSA no lo necesita y es el siguiente paso. Falta Conan. |
| Bloqueo principal para ARM64 | El independiente de ReSA es x86 con imagen de datos en `0x400000`: 2.988 `StaticRef` y 817 `VALIDATE_SIZE`. Hay que convertirlos en variables reales antes de compilar a 64 bits. |

## Hito 3: ejecución independiente en escritorio (03/12/2026)

- ReSA compila (ASI Debug) y `gta_sa_standalone.exe` enlaza sin errores en este equipo.
- Con los datos del usuario y **partida nueva**, reproduce la cinemática del aeropuerto y deja a CJ en el callejón de Ganton con el HUD. Ejecutó 0 instrucciones del exe original en 60 s.
- Detalle, límites y la incidencia de la primera ejecución en [STANDALONE_STATUS.md](STANDALONE_STATUS.md).

## Hito 6: ARM64 (iniciado el 03/12/2026)

- Rama `android-port` de ReSA en `engine/resa`.
- Inventario de direcciones fijas: 2.845 `StaticRef`, 542 accesos crudos y 137 llamadas por dirección. Los 13.562 registros de hooks ya están desactivados en Android.
- Los datos iniciales del exe se pueden extraer de la copia del usuario: coinciden en un 90 % de bytes y solo 17 direcciones usadas requieren revisión.
- Decisión gráfica: núcleo RenderWare de ReSA con un driver GLES3 nuevo, basado en el backend gl3 de librw.
- **El motor todavía no compila para aarch64.** Frentes abiertos en [ARM64_PORT.md](ARM64_PORT.md).

Nivel de aceptación alcanzado (sección 61): **3, ejecución independiente en escritorio (Windows x86)**, sin control humano ni misión completada. El nivel 4 (compilación ARM64) requiere antes eliminar las direcciones fijas.
