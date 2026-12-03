# Compilación de Touch Lab

El paquete `org.touchlab.evolved` usa Android Canvas y JNI. El código de entrada C++20 se compila para `arm64-v8a` con NDK `29.0.14206865`, API mínima 26 y objetivo 36. La compilación local usa `javac`, D8, AAPT2, `zipalign` y `apksigner` del SDK instalado. El proyecto no necesita servicios remotos para compilar después de instalar estas herramientas y generar los recursos.

```powershell
.\scripts\build_android.ps1 -Variant both
.\scripts\test_android.ps1
```

La librería nativa se almacena sin comprimir en la APK. El script exige alineación de al menos 16 384 bytes en los segmentos `LOAD`, comprueba el desplazamiento real de la biblioteca dentro del ZIP y ejecuta `zipalign -c -P 16 4`. La firma de depuración se verifica con `apksigner`. `release-unsigned.apk` está disponible para una firma posterior. [Documentación de Android sobre páginas de 16 KB](https://developer.android.com/guide/practices/page-sizes)

El paquete incorpora los manifiestos, layouts, temas y PNG de 256 px del kit. Los SVG, las vistas previas, la fuente y los demás tamaños son recursos de autoría y distribución independiente.
