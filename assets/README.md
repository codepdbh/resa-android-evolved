# Recursos de Touch Lab

Los pictogramas originales se editan en `controls/source/svg/`. `scripts/generate_assets.ps1` materializa los SVG que falten y genera los tres tamaños PNG, los perfiles, las vistas previas y el atlas. Los archivos SVG existentes conservan sus cambios al regenerar.

Cada PNG contiene la silueta blanca sobre fondo alfa. El consumidor aplica la placa, el borde y el tinte según `controls/themes/`. Las vistas previas simulan un marco con recorte y presentan las acciones opcionales con un punto verde. Los PNG de perfil en la raíz de `controls/previews/` están en 16:9. Las demás proporciones están en sus propias carpetas.

- [Manifiesto](controls/controls_manifest.json)
- [Atlas y rectángulos](controls/atlas/controls.json)
- [Catálogo visual](controls/previews/contact_sheet.png)
- [Diseño de layouts](../docs/TOUCH_LAYOUTS.md)
