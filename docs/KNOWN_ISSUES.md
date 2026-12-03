# Límites de verificación

- La compatibilidad con páginas de 16 KB se comprobó mediante análisis ELF y ZIP. La ejecución de la versión 0.1.0 se verificó en un dispositivo con páginas de 4 KB.
- En la versión 0.1.0 los eventos con varios punteros se ejercitaron mediante `MotionEvent` sintéticos. La prueba de ADB verificó una pulsación de pantalla y su llegada al código nativo.
- La API mínima declarada es 26. La ejecución comprobada fue en API 37. La versión 0.2.0 y su editor quedan pendientes de ejecución en un dispositivo Android.
- El soporte de mandos del laboratorio cubre los ejes del stick izquierdo y el botón A. Los mandos físicos, el giroscopio, la vibración y el remapeo quedan pendientes de verificación o implementación.
- El `gta_sa.exe` local es la versión 1.0 con SecuROM (código cifrado). No sirve para el modo ASI de GTA Reversed ni de ReSA ni para la validación par a par, y no se descifrará. Véase [GAME_BINARY_AUDIT.md](GAME_BINARY_AUDIT.md).
- GTA Reversed y ReSA no tienen licencia explícita, y ReSA incrusta bytes del exe de Rockstar (`DatosExe/Imagen`). Ningún binario con ese código o esos bytes debe distribuirse sin una decisión expresa del usuario. Véase [ENGINE_COMPARISON.md](ENGINE_COMPARISON.md#6-licencias-y-redistribución).
- El ejecutable independiente de ReSA compila y arranca una partida nueva en este equipo ([STANDALONE_STATUS.md](STANDALONE_STATUS.md)). La primera ejecución se quedó parada a los 10 s, probablemente por `PrintWindow` del lanzador, ya sustituido. Falta repetirla con más duración para descartar un fallo del motor.
- El selector de perfiles y las opciones están disponibles en español e inglés. El catálogo de acciones y nombres de perfil se presenta en español.
