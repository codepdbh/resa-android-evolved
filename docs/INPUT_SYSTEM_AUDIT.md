# Auditoría de entrada táctil

El inventario define acciones para un kit de entrada genérico. Los identificadores son parte del contrato de Touch Lab. Las capacidades pertenecen a la aplicación que aloja los perfiles.

Android entrega los IDs de puntero a `TouchSurface.onTouchEvent`. `TouchInput` captura cada ID de forma independiente. El host recibe pulsos, estado de captura, ejes o desplazamiento. Un cambio de perfil, la pérdida de foco o `ACTION_CANCEL` libera todo el estado.

| Comportamiento | Entrada | Momento de activación | Función |
| --- | --- | --- | --- |
| `press` | Digital | Contacto inicial, un pulso | `Input::down` |
| `hold` | Digital | Un pulso inicial y un estado mantenido hasta la liberación o cancelación | `Input::down`, `Input::sample` |
| `release` | Digital | Al levantar un puntero capturado, un pulso | `Input::up` |
| `repeat` | Digital | Contacto inicial, espera de 350 ms e intervalo de 100 ms | `Input::down`, `Input::sample` |
| `axis` | Analógica | Captura y desplazamiento, con zona muerta en los sticks | `Input::set_position` |
| `delta` | Analógica | Diferencia entre posiciones de un puntero capturado | `Input::set_position` |

## Inventario

| Identificador | Acción | Entrada | Icono | Perfiles | Condiciones adicionales |
| --- | --- | --- | --- | --- | --- |
| `pause` | Pausa | `press` | `pause` | on_foot, combat, car, car_buttons, motorcycle, bicycle, boat, plane, plane_vtol, plane_buttons, helicopter, train, swimming, diving, jetpack, parachute, parachute_deployed, tank, forklift, special_vehicle, fire_engine, remote_ground, remote_air, minigames, precision_activity | Perfil activo |
| `resume` | Reanudar | `press` | `resume` | paused | Perfil activo |
| `map` | Mapa | `press` | `map` | on_foot, menu | menu · map_available |
| `settings` | Configuración | `press` | `settings` | menu, paused | Perfil activo |
| `save` | Guardar | `press` | `save` | menu, paused | menu · save_available, paused · save_available |
| `back` | Volver | `press` | `back` | menu, paused | Perfil activo |
| `confirm` | Confirmar | `press` | `confirm` | minigames, precision_activity, menu | Perfil activo |
| `cancel` | Cancelar | `press` | `cancel` | minigames, precision_activity, menu | Perfil activo |
| `camera` | Cambiar cámara | `press` | `camera` | on_foot, combat, car, car_buttons, motorcycle, bicycle, boat, plane, plane_vtol, plane_buttons, helicopter, train, swimming, diving, jetpack, parachute, parachute_deployed, tank, forklift, special_vehicle, fire_engine, remote_ground, remote_air | Perfil activo |
| `camera_reset` | Centrar cámara | `press` | `camera_reset` | diving | Perfil activo |
| `interact` | Interactuar | `press` | `interact` | on_foot, minigames | on_foot · interaction |
| `skip_cutscene` | Omitir escena | `press` | `skip_cutscene` | cutscenes | cutscenes · skippable |
| `edit_controls` | Editar controles | `press` | `edit_controls` | menu, paused | Perfil activo |
| `hide_controls` | Ocultar controles | `press` | `hide_controls` | menu | menu · overlay_visible |
| `show_controls` | Mostrar controles | `press` | `show_controls` | menu | menu · overlay_hidden |
| `jump` | Saltar | `press` | `jump` | on_foot, combat | Perfil activo |
| `climb` | Trepar | `press` | `climb` | on_foot | on_foot · obstacle |
| `crouch` | Agacharse | `press` | `crouch` | on_foot, combat | Perfil activo |
| `enter_vehicle` | Entrar al vehículo | `press` | `enter_vehicle` | on_foot | on_foot · near_vehicle |
| `exit_vehicle` | Salir del vehículo | `press` | `exit_vehicle` | car, car_buttons, motorcycle, bicycle, boat, plane, plane_vtol, plane_buttons, helicopter, train, tank, forklift, special_vehicle, fire_engine, remote_ground, remote_air | Perfil activo |
| `weapon_next` | Arma siguiente | `press` | `weapon_next` | combat | Perfil activo |
| `weapon_previous` | Arma anterior | `press` | `weapon_previous` | combat | Perfil activo |
| `reload` | Recargar | `press` | `reload` | combat | combat · reloadable |
| `target_lock` | Fijar objetivo | `press` | `target_lock` | combat, plane, plane_vtol, helicopter | combat · lock_on, helicopter · lock_on, plane · lock_on, plane_vtol · lock_on |
| `target_next` | Objetivo siguiente | `press` | `target_next` | combat | combat · lock_on |
| `target_previous` | Objetivo anterior | `press` | `target_previous` | combat | combat · lock_on |
| `melee` | Cuerpo a cuerpo | `press` | `melee` | combat | combat · unarmed |
| `attack_alt` | Ataque secundario | `press` | `attack_alt` | combat | combat · alternate |
| `photo` | Fotografiar | `press` | `photo` | combat | combat · camera_tool |
| `positive_response` | Respuesta afirmativa | `press` | `positive_response` | on_foot | on_foot · dialogue |
| `negative_response` | Respuesta negativa | `press` | `negative_response` | on_foot | on_foot · dialogue |
| `recruit` | Reclutar | `press` | `recruit` | on_foot | on_foot · team |
| `follow` | Ordenar seguimiento | `press` | `follow` | on_foot | on_foot · team |
| `stay` | Ordenar permanecer | `press` | `stay` | on_foot | on_foot · team |
| `dismiss` | Disolver grupo | `press` | `dismiss` | on_foot | on_foot · team |
| `radio_next` | Emisora siguiente | `press` | `radio_next` | car, motorcycle | car · radio, motorcycle · radio |
| `radio_previous` | Emisora anterior | `press` | `radio_previous` | car, motorcycle | car · radio, motorcycle · radio |
| `nitro` | Activar impulso | `press` | `nitro` | car | car · boost |
| `hydraulics` | Activar suspensión | `press` | `hydraulics` | car | car · suspension |
| `submission` | Acción de actividad | `press` | `submission` | car, train, fire_engine | car · activity, fire_engine · activity, train · activity |
| `landing_gear` | Tren de aterrizaje | `press` | `landing_gear` | plane, plane_vtol, plane_buttons | plane · retractable_gear, plane_buttons · retractable_gear, plane_vtol · retractable_gear |
| `vtol` | Cambiar modo VTOL | `press` | `vtol` | plane_vtol | Perfil activo |
| `leave_water` | Salir del agua | `press` | `leave_water` | swimming | swimming · ledge |
| `detach` | Retirar propulsor | `press` | `detach` | jetpack | Perfil activo |
| `deploy` | Desplegar paracaídas | `press` | `deploy` | parachute | Perfil activo |
| `pickup` | Recoger | `press` | `pickup` | special_vehicle | special_vehicle · load |
| `drop` | Soltar | `press` | `drop` | special_vehicle | special_vehicle · load |
| `rhythm` | Marcar ritmo | `press` | `rhythm` | minigames | minigames · rhythm |
| `weights` | Levantar peso | `press` | `weights` | minigames | minigames · exercise |
| `casino` | Acción de mesa | `press` | `casino` | minigames | minigames · table |
| `arcade` | Acción arcade | `press` | `arcade` | minigames | minigames · arcade |
| `action` | Acción contextual | `press` | `interact` | bicycle, boat, helicopter, swimming, remote_ground, remote_air | bicycle · activity, boat · activity, helicopter · mechanism, remote_air · mechanism, remote_ground · mechanism, swimming · interaction |
| `look_back` | Mirar atrás | `hold` | `look_back` | car_buttons, boat, plane, parachute | Perfil activo |
| `look_left` | Mirar a la izquierda | `hold` | `left` | car_buttons | Perfil activo |
| `look_right` | Mirar a la derecha | `hold` | `right` | car_buttons | Perfil activo |
| `sprint` | Esprintar | `hold` | `sprint` | on_foot | Perfil activo |
| `fire` | Disparar | `hold` | `fire` | combat, jetpack, tank | combat · ranged, jetpack · ranged |
| `aim` | Apuntar | `hold` | `aim` | combat, jetpack | combat · ranged, jetpack · ranged |
| `block` | Bloquear | `hold` | `block` | combat | combat · unarmed |
| `steer_left` | Girar a la izquierda | `hold` | `left` | car_buttons, parachute_deployed | Perfil activo |
| `steer_right` | Girar a la derecha | `hold` | `right` | car_buttons, parachute_deployed | Perfil activo |
| `accelerate` | Acelerar | `hold` | `accelerate` | car, car_buttons, motorcycle, tank, forklift, special_vehicle, fire_engine, remote_ground | Perfil activo |
| `brake` | Frenar | `hold` | `brake` | car, car_buttons, motorcycle, bicycle, boat, train, tank, forklift, special_vehicle, fire_engine, remote_ground | Perfil activo |
| `reverse` | Marcha atrás | `hold` | `reverse` | car, car_buttons, boat, train | boat · reverse, car · reverse, car_buttons · reverse, train · reverse |
| `handbrake` | Freno de mano | `hold` | `handbrake` | car, car_buttons, motorcycle | Perfil activo |
| `horn` | Bocina | `hold` | `horn` | car, car_buttons, motorcycle, train | train · horn |
| `driveby` | Disparar desde el vehículo | `hold` | `fire` | car, motorcycle, boat | boat · passenger_action, car · passenger_action, motorcycle · passenger_action |
| `hydraulics_up` | Elevar suspensión | `hold` | `ascend` | car | car · suspension |
| `hydraulics_down` | Bajar suspensión | `hold` | `descend` | car | car · suspension |
| `lean_forward` | Inclinar hacia delante | `hold` | `lean_forward` | motorcycle, bicycle, parachute_deployed | Perfil activo |
| `lean_back` | Inclinar hacia atrás | `hold` | `lean_back` | motorcycle, bicycle, parachute_deployed | Perfil activo |
| `wheelie` | Levantar rueda delantera | `hold` | `wheelie` | motorcycle | motorcycle · shortcuts |
| `stoppie` | Levantar rueda trasera | `hold` | `stoppie` | motorcycle | motorcycle · shortcuts |
| `pedal` | Pedalear | `hold` | `pedal` | bicycle | Perfil activo |
| `boat_throttle` | Acelerar en el agua | `hold` | `boat_throttle` | boat | Perfil activo |
| `pitch_up` | Elevar morro | `hold` | `pitch_up` | plane_buttons | Perfil activo |
| `pitch_down` | Bajar morro | `hold` | `pitch_down` | plane_buttons | Perfil activo |
| `roll_left` | Alabeo a la izquierda | `hold` | `roll_left` | plane_buttons | Perfil activo |
| `roll_right` | Alabeo a la derecha | `hold` | `roll_right` | plane_buttons | Perfil activo |
| `yaw_left` | Guiñada a la izquierda | `hold` | `yaw_left` | plane, plane_vtol, plane_buttons, helicopter, jetpack, remote_air | Perfil activo |
| `yaw_right` | Guiñada a la derecha | `hold` | `yaw_right` | plane, plane_vtol, plane_buttons, helicopter, jetpack, remote_air | Perfil activo |
| `throttle_up` | Aumentar potencia | `hold` | `throttle_up` | plane, plane_vtol, plane_buttons, remote_air | Perfil activo |
| `throttle_down` | Reducir potencia | `hold` | `throttle_down` | plane, plane_vtol, plane_buttons, remote_air | Perfil activo |
| `air_brake` | Freno aéreo | `hold` | `air_brake` | plane, plane_buttons | plane · air_brakes, plane_buttons · air_brakes |
| `aircraft_fire` | Acción aérea primaria | `hold` | `fire` | plane, plane_vtol, helicopter | helicopter · primary_tool, plane · primary_tool, plane_vtol · primary_tool |
| `aircraft_alt_fire` | Acción aérea secundaria | `hold` | `attack_alt` | plane, plane_vtol, helicopter | helicopter · secondary_tool, plane · secondary_tool, plane_vtol · secondary_tool |
| `nozzle_up` | Subir toberas | `hold` | `nozzle_up` | plane_vtol | Perfil activo |
| `nozzle_down` | Bajar toberas | `hold` | `nozzle_down` | plane_vtol | Perfil activo |
| `train_speed_up` | Aumentar velocidad ferroviaria | `hold` | `train_speed_up` | train | Perfil activo |
| `train_speed_down` | Reducir velocidad ferroviaria | `hold` | `train_speed_down` | train | Perfil activo |
| `swim` | Nadar | `hold` | `swim` | swimming | Perfil activo |
| `swim_fast` | Nadar rápido | `hold` | `swim_fast` | swimming, diving | Perfil activo |
| `dive` | Sumergirse | `hold` | `dive` | swimming, diving | Perfil activo |
| `surface` | Emerger | `hold` | `surface` | diving | Perfil activo |
| `ascend` | Ascender | `hold` | `ascend` | helicopter, jetpack | Perfil activo |
| `descend` | Descender | `hold` | `descend` | helicopter, jetpack | Perfil activo |
| `glide` | Planear | `hold` | `glide` | parachute_deployed | Perfil activo |
| `turret_elevate` | Elevar torreta | `hold` | `pitch_up` | tank | tank · turret_pitch |
| `mechanism_up` | Elevar mecanismo | `hold` | `mechanism_up` | special_vehicle | Perfil activo |
| `mechanism_down` | Bajar mecanismo | `hold` | `mechanism_down` | special_vehicle | Perfil activo |
| `mechanism_rotate` | Girar mecanismo | `hold` | `mechanism_rotate` | special_vehicle | special_vehicle · rotation |
| `mechanism_extend` | Extender mecanismo | `hold` | `mechanism_extend` | special_vehicle | special_vehicle · extension |
| `fork_up` | Elevar horquillas | `hold` | `fork_up` | forklift | Perfil activo |
| `fork_down` | Bajar horquillas | `hold` | `fork_down` | forklift | Perfil activo |
| `water_spray` | Pulverizar agua | `hold` | `water_spray` | fire_engine | Perfil activo |
| `hold` | Mantener | `hold` | `hold` | minigames | minigames · timing |
| `running_machine` | Acción de cinta | `hold` | `running_machine` | minigames | minigames · exercise |
| `menu_up` | Arriba | `repeat` | `up` | menu | Perfil activo |
| `menu_down` | Abajo | `repeat` | `down` | menu | Perfil activo |
| `menu_left` | Izquierda | `repeat` | `left` | menu | Perfil activo |
| `menu_right` | Derecha | `repeat` | `right` | menu | Perfil activo |
| `zoom_in` | Aumentar zoom | `repeat` | `zoom_in` | precision_activity | Perfil activo |
| `zoom_out` | Reducir zoom | `repeat` | `zoom_out` | precision_activity | Perfil activo |
| `pedal_fast` | Pedalear rápido | `repeat` | `pedal_fast` | bicycle | Perfil activo |
| `tap_fast` | Pulsación rápida | `repeat` | `tap_fast` | minigames | minigames · timing |
| `tap_alternate` | Pulsación alternada | `repeat` | `tap_alternate` | minigames | minigames · timing |
| `throw` | Lanzar | `release` | `throw` | combat | combat · throwable |
| `bmx_jump` | Salto de bicicleta | `release` | `bmx_jump` | bicycle | Perfil activo |
| `basketball` | Lanzar balón | `release` | `basketball` | minigames, precision_activity | minigames · ball, precision_activity · ball |
| `billiards` | Golpear bola | `release` | `billiards` | minigames, precision_activity | minigames · cue, precision_activity · cue |
| `move_stick` | Movimiento | `axis` | `move_stick` | on_foot, combat, swimming, diving, parachute, parachute_deployed | Perfil activo |
| `steering_wheel` | Dirección analógica | `axis` | `steering_wheel` | car, motorcycle, bicycle, boat, tank, forklift, special_vehicle, fire_engine | Perfil activo |
| `flight_stick` | Alabeo y cabeceo | `axis` | `flight_stick` | plane, plane_vtol, remote_air | Perfil activo |
| `heli_stick` | Inclinación y desplazamiento | `axis` | `heli_stick` | helicopter | Perfil activo |
| `jetpack` | Desplazamiento con propulsor | `axis` | `jetpack` | jetpack | Perfil activo |
| `turret` | Girar torreta | `axis` | `turret` | tank, fire_engine | Perfil activo |
| `dpad` | Dirección | `axis` | `dpad` | minigames | Perfil activo |
| `slider` | Ajuste | `axis` | `slider` | Disponible para composición | Perfil activo |
| `power` | Ajuste de potencia | `axis` | `power` | precision_activity | Perfil activo |
| `remote` | Dirección remota | `axis` | `remote` | remote_ground | Perfil activo |
| `camera_stick` | Cámara flotante | `delta` | `camera_stick` | on_foot, combat, car, car_buttons, motorcycle, bicycle, boat, plane, plane_vtol, plane_buttons, helicopter, train, swimming, diving, jetpack, parachute, parachute_deployed, tank, forklift, special_vehicle, fire_engine, remote_ground, remote_air | Perfil activo |

El guardado está condicionado a `save_available`. Las acciones con capacidades requieren que el host las habilite. El laboratorio publica eventos semánticos para estas acciones.

[Gestos multitáctiles de Android](https://developer.android.com/develop/ui/views/touch-and-input/gestures/multi)
