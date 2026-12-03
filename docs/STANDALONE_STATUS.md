# Estado del ejecutable independiente (Windows x86)

Fecha: 03/12/2026. Base: ReSA `main` @ `d9b2031e`, sin modificaciones en su código fuente. Plataforma: Windows 11, x86 (WOW64), Direct3D 9.

## 1. Compilación reproducida

| Paso | Comando | Resultado |
| --- | --- | --- |
| Dependencias y ASI Debug | `python setup.py --build` en `upstream/resa`, con Conan 2.35 y la CMake de VS 2026 en el `PATH` del proceso | `bin/Debug/gta_reversed.asi`, **sin errores**, 1.203 `.obj` |
| Ejecutable independiente | [`scripts/link_resa_standalone.ps1`](../scripts/link_resa_standalone.ps1) | `.build/resa-standalone/gta_sa_standalone.exe`, `link exit=0`, sin símbolos sin resolver |

Herramientas usadas: Visual Studio 2026 Community (MSVC 14.51, v145), CMake 4.3.1 de VS y 4.2.0 de Conan, Python 3.14 y Conan 2.35 (instalado con `pip --user`).

Adaptación necesaria: el `enlazar.cmd` del upstream apunta a bibliotecas de Conan con los hashes de la caché de su autor (`reversing\CVehicle\conan-cache\p\b\imgui5396…`). El script genera una copia (`enlazar_local.cmd`) con las rutas de la caché local. El archivo del upstream no se modifica.

Ninguno de los dos pasos usa `gta_sa.exe`. La imagen de datos del exe va incrustada en el código fuente de ReSA.

## 2. Ejecución

Script: [`scripts/run_resa_standalone.ps1`](../scripts/run_resa_standalone.ps1), con el lanzador [`tools/launcher/NoFocusLauncher.cs`](../tools/launcher/NoFocusLauncher.cs). Condiciones:

- carpeta propia `.build/resa-run` con *junctions* a `anim`, `audio`, `data`, `models`, `movies` y `text` de la copia del usuario;
- partidas y ajustes en `.build/resa-run/userfiles`;
- ventana sin activar, en la esquina inferior derecha, con el audio del proceso silenciado y la consola de depuración oculta;
- ajustes globales de Windows guardados y restaurados (StickyKeys, salvapantallas, energía);
- FastLoader con `SaveGameToLoad = 0`, es decir, **partida nueva**.

### Ejecución `nueva2-20261203-170539` (60 s)

| Medida | Valor |
| --- | --- |
| Código original ejecutado | **0** (`codigo-original-distinto=0 hits=0 excepciones=0` en todos los latidos) |
| Estado del juego | 9 desde los 4 s hasta el final |
| Fotogramas | 1.347 en 58 s (unos 25 fps de contador, con ventana de 816×639, Debug y prioridad BelowNormal) |
| Scripts | `main` más los scripts de misión y de mundo (`intro`, `gfagnt`, `intman`, `hj`, `apcheck`, `flow`…). Se ejecutaron 317.493 comandos SCM. |
| Recorrido | Cinemática de introducción en el aeropuerto, área 14. Después Ganton: el jugador pasa de (2488, -1666, 13) a (2239, -1261, 23) y luego aparece en el callejón de la bici. |
| Final | Guardia de tiempo propia del exe (`0xDEAD0002`) a los 60 s. Es el cierre previsto, no un fallo. |

Capturas en `.build/resa-runs/nueva2-20261203-170539/`, no versionadas:

- `cap_t0020.png`: cinemática del aeropuerto (CJ y la cinta de equipajes);
- `cap_t0045.png`: CJ en el callejón con la bici, el marcador de misión, el HUD (puño, hora y $350) y el radar.

Las capturas se toman de la pantalla, así que pueden incluir partes de otras ventanas si la del juego está tapada.

### Ejecución `nueva-20261203-165753`: incidencia

El juego se quedó sin avanzar a los 10 s, en estado 9, con un hilo al 100 % de CPU. Esa ejecución usaba `PrintWindow(PW_RENDERFULLCONTENT)` cada 15 s sobre la ventana D3D9. Al sustituirlo por una copia de pantalla, la siguiente ejecución completó 60 s sin problemas. **Hipótesis no confirmada:** la interferencia la causaba el lanzador, no el motor. Hay que repetir con más tiempo para descartar un fallo intermitente del juego.

En esa ejecución el lanzador tampoco restauró los ajustes globales, porque falló al leer el código de salida. Se restauraron a mano (StickyKeys `0x102` a `0x1FE`) y el lanzador ya los restaura en un bloque `finally`.

## 3. Lo que esto demuestra y lo que no

Demuestra:

- la base elegida compila y enlaza en este equipo desde un clon limpio;
- con los datos del usuario arranca una partida nueva, reproduce la introducción y entra en el juego, sin el exe original y sin ejecutar código original.

No demuestra, porque no se ha probado:

- jugar con control humano;
- terminar la misión 1;
- recorrer el mapa;
- guardar y cargar;
- sesiones largas;
- Release;
- otras GPU;
- audio, que se ejecutó silenciado y no se escuchó.

Tampoco cambia nada para ARM64: el ejecutable sigue dependiendo de la imagen de datos en `0x400000` (véase [ENGINE_COMPARISON.md](ENGINE_COMPARISON.md#5-lo-que-falta-para-arm64-el-bloqueo-principal)).

Nivel de aceptación (sección 61): **3, ejecución independiente en escritorio**, con las limitaciones anteriores. Este ejecutable es la referencia de comportamiento para comparar el port de 64 bits.
