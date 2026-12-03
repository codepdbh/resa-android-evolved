# reSA — Android Evolved

Adaptación nativa en desarrollo de **Grand Theft Auto: San Andreas** (PC, 2005) a Android ARM64, basada en el trabajo de reconstrucción de la comunidad ([ReSA](https://github.com/pedrokilo/ReSA) y [GTA Reversed](https://github.com/gta-reversed/gta-reversed)). Sigue la línea de [re3 Android Evolved](https://github.com/codepdbh/re3-android-port-evolved) y [reVC Android Evolved](https://github.com/codepdbh/revc-android-port-evolved).

> [!IMPORTANT]
> Proyecto no oficial, sin relación con Rockstar Games ni Take-Two Interactive. **No incluye ningún archivo del juego.** Para usarlo hace falta una copia legítima de GTA San Andreas para PC; los datos se importan desde la copia del propio usuario.

## Estado

| Nivel | Estado |
| --- | --- |
| Auditoría de controles y assets táctiles | ✅ Hecho: 126 SVG, 378 PNG, 131 acciones semánticas y 29 perfiles contextuales |
| Laboratorio táctil Android (Touch Lab) | ✅ APK ARM64 de pruebas, con editor de controles |
| Auditoría del ejecutable y comparación de motores | ✅ Base elegida: ReSA ([docs](docs/ENGINE_COMPARISON.md)) |
| Ejecución independiente en Windows x86 (referencia) | ✅ Partida nueva, cinemática de introducción y CJ en Ganton, sin el exe original ([docs](docs/STANDALONE_STATUS.md)) |
| Motor compilando para ARM64 | 🚧 En curso ([docs](docs/ARM64_PORT.md)) |
| APK con el juego | ⏳ Pendiente |

Todavía **no hay una versión jugable en Android**. El detalle de cada hito, con sus límites, está en [docs/DEVELOPMENT_STATUS.md](docs/DEVELOPMENT_STATUS.md).

## Contenido del repositorio

- `assets/`: controles táctiles propios (SVG editables, PNG, atlas, temas, layouts y previews) y la tipografía Inter ([OFL](assets/fonts/OFL.txt)).
- `native/input/`: sistema de entrada táctil en C++20 (punteros independientes, ejes, cámara, repetición y cancelación).
- `android/`: Touch Lab, el laboratorio Android para probar los perfiles táctiles.
- `tools/` y `scripts/`: generación y validación de assets, compilación Android, auditoría del ejecutable, inventario de direcciones fijas, censo de errores ARM64 y lanzador de pruebas de escritorio sin foco.
- `docs/`: auditorías, decisiones técnicas y resultados.

El código del motor (rama `android-port` de ReSA) **todavía no se publica aquí**. ReSA y GTA Reversed no tienen licencia explícita, y el port aún depende de datos extraídos del ejecutable original. Véase [docs/ENGINE_COMPARISON.md](docs/ENGINE_COMPARISON.md#6-licencias-y-redistribución).

## Compilar el laboratorio táctil

Requisitos: PowerShell, Python 3 y Android SDK (Platform 36, Build Tools 36.0.0, NDK 29.0.14206865), con JDK 21 o posterior.

```powershell
.\scripts\generate_assets.ps1
.\scripts\validate_assets.ps1
python .\tools\audit_controls.py
python .\tools\test_profile_documents.py
.\scripts\build_android.ps1
.\scripts\test_android.ps1   # instala y prueba en un dispositivo ARM64 autorizado por ADB
```

El motor de entrada también se compila y se prueba en escritorio:

```sh
cmake -S . -B .build/desktop -DCMAKE_BUILD_TYPE=Debug
cmake --build .build/desktop --config Debug
ctest --test-dir .build/desktop -C Debug --output-on-failure
```

## Créditos

- [ReSA](https://github.com/pedrokilo/ReSA) (Pedro De Jesús Limón) y [GTA Reversed](https://github.com/gta-reversed/gta-reversed), con sus colaboradores y el proyecto [plugin-sdk](https://github.com/DK22Pac/plugin-sdk).
- [re3](https://github.com/GTAmodding/re3), [librw](https://github.com/aap/librw) y [openSA](https://github.com/LakoMoor/openSA), como referencias.
- [SilentPatch](https://github.com/CookiePLMonster/SilentPatch) (MIT), integrado en ReSA.
- Tipografía [Inter](https://rsms.me/inter/) (SIL Open Font License).

Grand Theft Auto y San Andreas son marcas de Take-Two Interactive Software. Este proyecto no está respaldado ni aprobado por ellos.
