# Resultados de pruebas

Verificación del 3 de diciembre de 2026 para Touch Lab.

## Versión 0.2.0

- La prueba JVM pasó para la migración de preferencias y documentos de versión 1, la exportación y relectura de versión 2, la validación de tipos y la detección de colisiones. Los 29 layouts predeterminados pasaron el mismo validador de hitboxes que usa el editor Android. La JVM usa JSON-java como dependencia de prueba. La APK usa la API JSON del sistema. [JSON-java 20250517](https://github.com/stleary/JSON-java/releases/tag/20250517)
- Se verificaron las 174 vistas previas y los 464 casos del validador de assets. La batería de entrada C++ pasó en CTest sobre WSL. Se generaron ambas APK ARM64 y se verificó su alineación de 16 KB.
- ADB no detectó un dispositivo autorizado durante la compilación de 0.2.0. La prueba Android incorpora casos para cancelar un arrastre, ocultar un control, volver a cargar su perfil e importarlo. Estos casos y la interacción con el selector SAF quedan pendientes de ejecución en un dispositivo.

[Informe de compilación 0.2.0](../dist/build-report.json) · [Hashes](../dist/SHA256SUMS.txt)

## Versión 0.1.0

| Prueba | Resultado |
| --- | --- |
| Assets | Se validaron 126 SVG, 378 PNG con alfa, las referencias del manifiesto y cada región del atlas. |
| Layouts | Pasaron 464 comprobaciones de límites y colisiones de hitboxes, incluidos los perfiles espejados. Se verificaron 174 previews. |
| Entrada C++20 | CTest en Ubuntu sobre WSL pasó 1 de 1 pruebas. La batería cubre captura múltiple, ejes, zona muerta, pulsos, repetición, liberación, cancelación y cambio de perfil. |
| Empaquetado ARM64 | Ambas APK contienen ELF AArch64. Los segmentos `LOAD` y el desplazamiento de la biblioteca en la APK cumplen la alineación de 16 KB. Se verificó la firma debug. |
| Redmi Note 8 | Se instaló y abrió la APK debug en Android 17, API 37, con páginas de 4 KB. Pasaron la batería C++ en ARM64, los eventos multitáctiles sintéticos en la vista Android y un toque enviado por ADB. |
| Editor | Los eventos de edición quedaron aislados de los pulsos del motor de entrada. Un JSON con hitboxes superpuestas se rechazó y conservó la geometría previa. |

Una instalación seguida de arranque no emitió los marcadores de prueba. El lanzador de pruebas se ajustó para repetir el arranque de Touch Lab una vez si faltan esos marcadores. La ejecución posterior pasó las tres verificaciones y capturó la ventana del laboratorio. El informe del dispositivo identifica la APK exacta por SHA-256.

[Informe del dispositivo](../dist/verified-0.1.0/device-test.json) · [Captura](../dist/verified-0.1.0/touch-lab-device.png) · [Informe de empaquetado](../dist/verified-0.1.0/build-report.json) · [APK debug verificada](../dist/verified-0.1.0/Touch-Lab-arm64-debug.apk)
