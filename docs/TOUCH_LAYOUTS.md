# Distribución táctil

Los perfiles se construyen a partir de anclajes a ambos bordes de la zona segura. Su escala usa la menor proporción entre `ancho seguro / 700` y `alto seguro / 540`. Las coordenadas `x` e `y`, el diámetro visual y la zona de contacto están en unidades del layout. El alto de referencia es de 540 unidades. La zona de cámara usa un rectángulo y sus gestos producen deltas. Los sticks, crucetas y sliders publican ejes. Los controles digitales publican pulsos o estados mantenidos.

Los perfiles de suelo, conducción y vuelo reservan espacio a la izquierda para un stick cuando corresponde. El lado derecho aloja las acciones de pulgar y deja una zona cercana al centro para gestos de cámara. Trenes y cinemáticas tienen perfiles sin stick. El perfil de caída incorpora `deploy` y el perfil con paracaídas abierto incorpora `glide`. Los perfiles de maquinaria, montacargas y rescate disponen de capacidades independientes. Las teclas opcionales de los perfiles se habilitan con el campo `capability`.

Las vistas previas representan los controles habilitados en conjunto para revisión visual. Se generaron en 4:3, 16:9, 16:10, 18:9, 19.5:9 y 20:9. [Vista de avión VTOL](../assets/controls/previews/plane_vtol.png) · [Tableta 16:10](../assets/controls/previews/16x10/on_foot.png)

En Android se aplican los insets del sistema y del recorte antes de distribuir los controles. El espejado horizontal se realiza sobre ese rectángulo. El editor valida el área segura y la ausencia de solapamientos en el ancho de referencia más estrecho. Un gesto cancelado restaura la posición desde la que se inició. Los controles ocultos se muestran atenuados durante la edición y conservan su zona asignada para que puedan volver a activarse. [Zonas seguras de Android](https://developer.android.com/develop/ui/views/layout/display-cutout)

## Perfiles exportables

Cada documento JSON tiene un `profile`, una `version` y un objeto `controls` con los ajustes por acción. La versión 2 guarda diferencias de posición, escala, visibilidad, opacidad y color. Los campos para sensibilidad, zona muerta, inversión por eje y tipo de joystick se admiten según el control. Si omites un campo, se aplica el valor general o el valor del layout. Las preferencias anteriores y los documentos de versión 1 conservan su geometría al abrirlos.

```json
{
  "version": 2,
  "profile": "on_foot",
  "controls": {
    "map": { "hidden": true },
    "jump": { "opacity": 72, "tint": "#83AC5F" },
    "move_stick": { "stick": "fixed", "dead_zone": 0.15 }
  }
}
```

Selecciona el perfil correspondiente antes de importar. El editor conserva el perfil activo si el documento contiene controles desconocidos, parámetros incompatibles, posiciones fuera del área segura o botones superpuestos. **Restablecer** dentro del ajuste de un control intenta recuperar sus valores de fábrica y comprueba que la posición siga disponible.
