package org.resa.evolved;

import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.LightingColorFilter;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.PorterDuff;
import android.graphics.PorterDuffColorFilter;
import android.graphics.RectF;
import android.util.Log;
import android.view.HapticFeedbackConstants;
import android.view.MotionEvent;
import android.view.View;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

/**
 * El mando tactil del juego: dibuja las disposiciones de assets/controls (las del Touch Lab) sobre la superficie de
 * SDL y manda su estado al mando virtual de SDL que crea libmain.so (mando_tactil.cpp). La disposicion sigue al juego
 * (a pie, armado, en coche, en moto...: estado_juego.cpp).
 *
 * Como en los GTA de movil: un dedo en cualquier sitio libre de la mitad izquierda hace aparecer ahi el stick de
 * movimiento; uno en la mitad derecha mueve la camara deslizando. Los botones vibran al pulsarlos. El boton de editar
 * (arriba, en el centro) deja mover y cambiar de tamano cada boton, y ajustar la opacidad, el tamano de todos, la
 * sensibilidad de la camara y la vibracion; se guarda por disposicion. En los menus no hay botones: los toques pasan a
 * SDL, que los da al juego como raton.
 */
final class MandoTactil extends View {
    static native void nativeEstado(float[] ejes, int botones);
    static native int nativeContexto();
    static native int nativeIdioma();

    // estado_juego.cpp: CONTEXTO_*
    private static final String[] DISPOSICIONES = {
        null, "on_foot", "combat", "car", "motorcycle", "bicycle", "boat", "helicopter", "plane", "train", "cutscenes",
    };

    // SDL_GameControllerButton; el juego los lee como un mando de PS2 por USB (window_sdl2.cpp, controllerButtons)
    private static final int A = 0, B = 1, X = 2, Y = 3, BACK = 4, START = 6, L3 = 7, R3 = 8, L1 = 9, R1 = 10,
        ARRIBA = 11, ABAJO = 12, IZQUIERDA = 13, DERECHA = 14;
    // SDL_GameControllerAxis
    private static final int EJE_LX = 0, EJE_LY = 1, EJE_RX = 2, EJE_RY = 3, GATILLO_L = 4, GATILLO_R = 5;
    // acciones que son un gatillo (L2, R2) o empujan el stick izquierdo, no un boton
    private static final int SIN_BOTON = -1, ES_L2 = -2, ES_R2 = -3, STICK_ADELANTE = -4, STICK_ATRAS = -5,
        TECLA_ESC = -6;

    /** La accion de los controles de PC con mando (ControllerConfig.cpp, InitDefaultControlConfigJoyPad). */
    private static int boton(String accion) {
        switch (accion) {
            // el menu de PC solo se abre con Esc del teclado (CPad::GetEscapeJustDown), no con Start
            case "pause": case "map": case "resume": return TECLA_ESC;
            case "sprint": case "accelerate": case "pedal": case "pedal_fast": case "confirm": case "skip_cutscene":
                return A;
            case "jump": case "climb": case "brake": case "reverse": return X;
            case "fire": case "melee": case "throw": case "photo": case "nitro": case "driveby": case "action":
                return B;
            case "enter_vehicle": case "exit_vehicle": case "back": case "cancel": return Y;
            case "crouch": case "horn": case "hydraulics": return L3;
            case "submission": return R3;
            // la bici: L1 sostenido carga el salto y al soltarlo salta (CBmx, LeftShoulder1)
            case "interact": case "attack_alt": case "bmx_jump": return L1;
            case "aim": case "block": case "target_lock": case "handbrake": return R1;
            case "camera": return BACK;
            case "recruit": case "follow": case "radio_next": case "menu_up": return ARRIBA;
            case "stay": case "dismiss": case "radio_previous": case "menu_down": return ABAJO;
            case "positive_response": case "menu_right": return DERECHA;
            case "negative_response": case "menu_left": return IZQUIERDA;
            case "weapon_previous": case "target_previous": return ES_L2;
            case "weapon_next": case "target_next": return ES_R2;
            case "lean_forward": case "stoppie": case "hydraulics_up": return STICK_ADELANTE;
            case "lean_back": case "wheelie": case "hydraulics_down": return STICK_ATRAS;
            default: return SIN_BOTON;
        }
    }

    /** Los controles con capacidad que se ven en cada disposicion (el resto dependen de cosas que aun no se leen). */
    private static Set<String> capacidades(String disposicion) {
        switch (disposicion) {
            case "on_foot": return conjunto("near_vehicle", "interaction");
            case "combat": return conjunto("ranged", "lock_on");
            case "car": case "motorcycle": return conjunto("radio");
            case "cutscenes": return conjunto("skippable");
            default: return conjunto();
        }
    }

    private static Set<String> conjunto(String... valores) { return new HashSet<>(Arrays.asList(valores)); }

    private static final int BOTON = 0, STICK = 1, STICK_DINAMICO = 2, CAMARA = 3;
    private static final long PULSACION_MS = 90;  // lo que dura una pulsacion corta: el juego lee el mando cada fotograma
    private static final float ZONA_MUERTA = 0.12f;

    private static final class Control {
        String accion;
        int tipo, boton;
        boolean derecha, soltar;  // soltar: actua al levantar el dedo (behavior "release")
        float x, y, tam, anchoHit, altoHit;
        Bitmap icono;
        boolean completo;  // un boton entero del diseno (placa, aro y glifo): se dibuja tal cual
        boolean octogonal;
        // el ajuste del jugador (editor), en unidades de la disposicion (alto 540)
        float ajusteX, ajusteY, ajusteEscala = 1;
        // en pantalla
        float cx, cy, radio;
        final RectF hit = new RectF();
        // estado
        int puntero = -1;
        float origenX, origenY, dedoX, dedoY;
        long hastaMs;
    }

    private final Paint pintura = new Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG);
    private final Paint texto = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Map<String, JSONObject> acciones = new HashMap<>();
    private final Map<String, Bitmap> iconos = new HashMap<>();
    private final Map<String, Bitmap> completos = new HashMap<>();
    private String prefijoCompletos;  // la carpeta de botones completos del tema ("complete_icons"), o null
    private Bitmap pomo;              // el pomo del stick en ese diseno
    private final LightingColorFilter iluminar = new LightingColorFilter(0xFFFFFFFF, 0x00383838);
    private final Map<String, List<Control>> cache = new HashMap<>();
    private final SharedPreferences ajustes;
    private JSONObject manifiesto;
    private List<Control> controles = new ArrayList<>();
    private String disposicion;
    private int glifo = Color.WHITE, carcasa = Color.BLACK, borde = Color.GRAY, acento = Color.GREEN;
    private final Path octogono = new Path();
    private final RectF destino = new RectF();
    // preferencias globales
    private float opacidad, tamano, sensibilidad;
    private boolean vibrar;
    // la camara libre: un dedo en la mitad derecha fuera de los botones
    private int punteroCamara = -1;
    private float camaraX, camaraY, camaraDX, camaraDY;
    private final float[] ejes = new float[6];
    private long ultimoContexto;
    private float escala = 1;

    // ---- el editor ----
    private Bitmap iconoEditar;
    private final RectF botonEditar = new RectF();
    private boolean editando;
    private Control elegido;
    private int punteroEdicion = -1;
    private float edicionX, edicionY;
    private static final int[] HERRAMIENTAS = {
        Textos.TAMANO_MENOS, Textos.TAMANO_MAS, Textos.OPACIDAD_MENOS, Textos.OPACIDAD_MAS, Textos.CAMARA_MENOS,
        Textos.CAMARA_MAS, Textos.VIBRACION_SI, Textos.DISENO, Textos.IMPORTAR, Textos.RESTABLECER, Textos.LISTO,
    };
    private static final int H_VIBRAR = 6, H_DISENO = 7, H_IMPORTAR = 8, H_RESTABLECER = 9, H_LISTO = 10;
    private static final int POR_FILA = 6;
    private final RectF[] herramientas = new RectF[HERRAMIENTAS.length];

    MandoTactil(Context contexto) {
        super(contexto);
        ajustes = contexto.getSharedPreferences("mando_tactil", Context.MODE_PRIVATE);
        for (int i = 0; i < herramientas.length; i++) herramientas[i] = new RectF();
        PersonalizacionControles.preparar();
        tema = ajustes.getString("tema", "gta");
        float opacidadTema = cargarRecursos();
        opacidad = ajustes.getFloat("opacidad", opacidadTema);
        tamano = ajustes.getFloat("tamano", 1f);
        sensibilidad = ajustes.getFloat("sensibilidad", 1f);
        vibrar = ajustes.getBoolean("vibrar", true);
        texto.setColor(Color.WHITE);
        texto.setTextAlign(Paint.Align.CENTER);
        setHapticFeedbackEnabled(true);
        postOnAnimation(this::fotograma);
    }

    // ---- recursos: los de la app o los que el jugador puso en /sdcard/reSA/Controles ----

    private String tema;

    /** Lee el manifiesto, el tema y los iconos de nuevo; la opacidad "normal" del tema. */
    private float cargarRecursos() {
        acciones.clear();
        iconos.clear();
        completos.clear();
        cache.clear();
        prefijoCompletos = null;
        pomo = null;
        float opacidadTema = 0.82f;
        try {
            manifiesto = json("controls/controls_manifest.json");
            JSONArray lista = manifiesto.getJSONArray("controls");
            for (int i = 0; i < lista.length(); i++) {
                JSONObject a = lista.getJSONObject(i);
                acciones.put(a.getString("id"), a);
            }
            JSONObject datos;
            try {
                datos = json("controls/themes/" + tema + ".json");
            } catch (Exception e) {
                tema = "olive";
                datos = json("controls/themes/olive.json");
            }
            opacidadTema = (float) datos.optDouble("normal", 0.82);
            glifo = Color.parseColor(datos.getString("glyph"));
            carcasa = Color.parseColor(datos.getString("shell"));
            borde = Color.parseColor(datos.getString("edge"));
            acento = Color.parseColor(datos.getString("accent"));
            String prefijo = datos.optString("complete_icons", "");
            prefijoCompletos = prefijo.isEmpty() ? null : prefijo;
            pomo = completo("stick_thumb");
            iconoEditar = icono("edit_controls");
        } catch (Exception e) {
            Log.e("reSA", "mando tactil: no se pudieron leer los controles", e);
            manifiesto = null;
        }
        return opacidadTema;
    }

    /** Tras importar: todo de nuevo, con la disposicion de ahora. */
    void recargar(String mensaje) {
        cargarRecursos();
        String actual = disposicion;
        disposicion = "\u0000";
        cambiar(actual);
        aviso = mensaje;
        avisoHasta = System.currentTimeMillis() + 4000;
        invalidate();
    }

    private String aviso;
    private long avisoHasta;

    // ---- disposiciones ----

    private List<Control> cargar(String nombre) throws Exception {
        List<Control> lista = cache.get(nombre);
        if (lista != null) return lista;
        lista = new ArrayList<>();
        JSONObject doc = json("controls/layouts/" + nombre + ".json");
        Set<String> visibles = capacidades(nombre);
        JSONArray entradas = doc.getJSONArray("controls");
        for (int i = 0; i < entradas.length(); i++) {
            JSONObject e = entradas.getJSONObject(i);
            String capacidad = e.optString("capability", "");
            if (!capacidad.isEmpty() && !visibles.contains(capacidad)) continue;
            JSONObject accion = acciones.get(e.getString("action"));
            if (accion == null) continue;
            Control c = new Control();
            c.accion = accion.getString("id");
            switch (e.getString("widget")) {
                case "stick": c.tipo = STICK; break;
                case "dynamic_stick": c.tipo = STICK_DINAMICO; break;
                case "camera": c.tipo = CAMARA; break;
                default: c.tipo = BOTON;
            }
            c.boton = boton(c.accion);
            if (c.tipo == BOTON && c.boton == SIN_BOTON) continue;  // sin equivalente en el mando de PC (aun)
            // "release" pulsa al soltar el dedo; el salto de la bici no: el juego carga mientras se sostiene
            c.soltar = "release".equals(accion.optString("behavior")) && c.boton != L1;
            c.derecha = e.getString("anchor").equals("right");
            c.x = (float) e.getDouble("x");
            c.y = (float) e.getDouble("y");
            c.tam = (float) e.getDouble("size");
            float hit = (float) e.getDouble("hit");
            c.anchoHit = (float) e.optDouble("width", hit);
            c.altoHit = (float) e.optDouble("height", hit);
            String idIcono = accion.getString("icon");
            // el PNG propio del jugador manda; si no, el boton completo del tema; si no, el icono con la placa
            Bitmap entero = PersonalizacionControles.iconoPropio(idIcono) == null ? completo(idIcono) : null;
            c.completo = entero != null;
            c.icono = entero != null ? entero : icono(idIcono);
            JSONObject spec = manifiesto.getJSONObject("icons").optJSONObject(accion.getString("icon"));
            c.octogonal = spec != null && "octagon".equals(spec.optString("shape"));
            leerAjuste(nombre, c);
            lista.add(c);
        }
        cache.put(nombre, lista);
        return lista;
    }

    private void leerAjuste(String nombre, Control c) {
        String valor = ajustes.getString(nombre + "." + c.accion, null);
        if (valor == null) return;
        String[] p = valor.split(",");
        try {
            c.ajusteX = Float.parseFloat(p[0]);
            c.ajusteY = Float.parseFloat(p[1]);
            c.ajusteEscala = Float.parseFloat(p[2]);
        } catch (RuntimeException e) {
            c.ajusteX = c.ajusteY = 0;
            c.ajusteEscala = 1;
        }
    }

    private void guardarAjustes() {
        SharedPreferences.Editor e = ajustes.edit();
        e.putFloat("opacidad", opacidad).putFloat("tamano", tamano).putFloat("sensibilidad", sensibilidad)
            .putBoolean("vibrar", vibrar);
        for (Map.Entry<String, List<Control>> d : cache.entrySet()) {
            for (Control c : d.getValue()) {
                String clave = d.getKey() + "." + c.accion;
                if (c.ajusteX == 0 && c.ajusteY == 0 && c.ajusteEscala == 1) e.remove(clave);
                else e.putString(clave, String.format(Locale.ROOT, "%.1f,%.1f,%.3f", c.ajusteX, c.ajusteY, c.ajusteEscala));
            }
        }
        e.apply();
    }

    private void colocar() {
        escala = getHeight() / 540f;
        for (Control c : controles) {
            c.cx = (c.derecha ? getWidth() - c.x * escala : c.x * escala) + c.ajusteX * escala;
            c.cy = (c.y + c.ajusteY) * escala;
            float t = escala * c.ajusteEscala * (c.tipo == CAMARA ? 1 : tamano);
            c.radio = c.tam * t / 2;
            float mw = c.anchoHit * t / 2, mh = c.altoHit * t / 2;
            c.hit.set(c.cx - mw, c.cy - mh, c.cx + mw, c.cy + mh);
        }
        float r = 22 * escala;
        botonEditar.set(getWidth() / 2f - r, 14 * escala, getWidth() / 2f + r, 14 * escala + 2 * r);
        // la barra del editor, arriba en el centro
        float ancho = 104 * escala, alto = 30 * escala, hueco = 6 * escala;
        for (int i = 0; i < herramientas.length; i++) {
            int fila = i / POR_FILA, col = i % POR_FILA;
            int enFila = Math.min(POR_FILA, herramientas.length - fila * POR_FILA);
            float x0 = (getWidth() - (ancho + hueco) * enFila + hueco) / 2;
            float x = x0 + col * (ancho + hueco), y = (66 + fila * 36) * escala;
            herramientas[i].set(x, y, x + ancho, y + alto);
        }
        texto.setTextSize(13 * escala);
    }

    private void cambiar(String nombre) {
        if (nombre == null ? disposicion == null : nombre.equals(disposicion)) return;
        soltarTodo();
        if (nombre == null && editando) salirEditor();
        disposicion = nombre;
        try {
            controles = nombre == null ? new ArrayList<>() : cargar(nombre);
        } catch (Exception e) {
            Log.e("reSA", "mando tactil: disposicion " + nombre, e);
            controles = new ArrayList<>();
        }
        colocar();
        invalidate();
    }

    @Override protected void onSizeChanged(int w, int h, int ow, int oh) { colocar(); }

    private void vibrar() {
        if (vibrar) performHapticFeedback(HapticFeedbackConstants.VIRTUAL_KEY,
            HapticFeedbackConstants.FLAG_IGNORE_GLOBAL_SETTING);
    }

    private boolean conEditor() { return disposicion != null && !"cutscenes".equals(disposicion); }

    // ---- toques ----

    @Override public boolean onTouchEvent(MotionEvent ev) {
        if (manifiesto == null) return false;
        int accion = ev.getActionMasked();
        if (editando) {
            editar(ev, accion);
            invalidate();
            return true;
        }
        if (disposicion == null) {
            raton(ev, accion);
            return true;
        }
        switch (accion) {
            case MotionEvent.ACTION_DOWN:
            case MotionEvent.ACTION_POINTER_DOWN: {
                int i = ev.getActionIndex();
                boolean tomado = bajar(ev.getPointerId(i), ev.getX(i), ev.getY(i));
                // un primer dedo que no toca nada sigue hacia SDL (el raton del juego, en los menus)
                if (!tomado && accion == MotionEvent.ACTION_DOWN) return false;
                break;
            }
            case MotionEvent.ACTION_MOVE:
                for (int i = 0; i < ev.getPointerCount(); i++) mover(ev.getPointerId(i), ev.getX(i), ev.getY(i));
                break;
            case MotionEvent.ACTION_UP:
            case MotionEvent.ACTION_POINTER_UP:
                subir(ev.getPointerId(ev.getActionIndex()));
                break;
            case MotionEvent.ACTION_CANCEL:
                soltarTodo();
                break;
        }
        invalidate();
        return true;
    }

    @Override public boolean performClick() { return super.performClick(); }

    // ---- los menus de PC con el dedo: el dedo lleva el cursor y el clic va al levantarlo, sostenido lo bastante para
    // que el juego lo lea (un toque rapido baja y sube el boton dentro de un mismo fotograma y el menu no lo ve);
    // arrastrar mantiene el boton pulsado (el mapa) ----

    private static final int RATON_PULSAR = 0, RATON_SOLTAR = 1, RATON_MOVER = 2, BOTON_PRINCIPAL = 1;
    private float ratonX, ratonY;
    private boolean ratonArrastrando;

    private void raton(MotionEvent ev, int accion) {
        float x = ev.getX(), y = ev.getY();
        try {
            switch (accion) {
                case MotionEvent.ACTION_DOWN:
                    ratonX = x;
                    ratonY = y;
                    ratonArrastrando = false;
                    org.libsdl.app.SDLActivity.onNativeMouse(0, RATON_MOVER, x, y, false);
                    break;
                case MotionEvent.ACTION_MOVE:
                    if (!ratonArrastrando && Math.hypot(x - ratonX, y - ratonY) > 14 * escala) {
                        ratonArrastrando = true;
                        org.libsdl.app.SDLActivity.onNativeMouse(BOTON_PRINCIPAL, RATON_PULSAR, ratonX, ratonY, false);
                    }
                    org.libsdl.app.SDLActivity.onNativeMouse(ratonArrastrando ? BOTON_PRINCIPAL : 0, RATON_MOVER, x, y, false);
                    break;
                case MotionEvent.ACTION_UP:
                    if (ratonArrastrando) {
                        org.libsdl.app.SDLActivity.onNativeMouse(0, RATON_SOLTAR, x, y, false);
                    } else {
                        org.libsdl.app.SDLActivity.onNativeMouse(0, RATON_MOVER, x, y, false);
                        postDelayed(() -> org.libsdl.app.SDLActivity.onNativeMouse(BOTON_PRINCIPAL, RATON_PULSAR, x, y, false), 60);
                        postDelayed(() -> org.libsdl.app.SDLActivity.onNativeMouse(0, RATON_SOLTAR, x, y, false), 160);
                    }
                    ratonArrastrando = false;
                    break;
                case MotionEvent.ACTION_CANCEL:
                    if (ratonArrastrando) org.libsdl.app.SDLActivity.onNativeMouse(0, RATON_SOLTAR, x, y, false);
                    ratonArrastrando = false;
                    break;
            }
        } catch (UnsatisfiedLinkError e) { /* SDL aun no */ }
    }

    private Control stickMovimiento() {
        for (Control c : controles) if (c.tipo == STICK || c.tipo == STICK_DINAMICO) return c;
        return null;
    }

    private boolean bajar(int id, float x, float y) {
        if (conEditor() && botonEditar.contains(x, y)) {
            vibrar();
            soltarTodo();
            editando = true;
            elegido = null;
            return true;
        }
        for (Control c : controles) {
            if (c.puntero >= 0 || !c.hit.contains(x, y)) continue;
            c.puntero = id;
            c.origenX = c.tipo == STICK_DINAMICO ? x : c.cx;
            c.origenY = c.tipo == STICK_DINAMICO ? y : c.cy;
            c.dedoX = x;
            c.dedoY = y;
            if (c.tipo == CAMARA) { punteroCamara = id; camaraX = x; camaraY = y; }
            if (c.tipo == BOTON) {
                vibrar();
                if (c.boton == TECLA_ESC) tecla(111 /* KeyEvent.KEYCODE_ESCAPE */);
            }
            return true;
        }
        if (disposicion == null) return false;
        // la mitad izquierda libre: el stick aparece bajo el dedo (como en los GTA de movil)
        Control stick = stickMovimiento();
        if (stick != null && stick.puntero < 0 && x < getWidth() / 2f && y > getHeight() * 0.3f) {
            stick.puntero = id;
            stick.origenX = stick.dedoX = x;
            stick.origenY = stick.dedoY = y;
            return true;
        }
        // la mitad derecha libre: camara
        if (punteroCamara < 0 && x > getWidth() / 2f) {
            punteroCamara = id;
            camaraX = x;
            camaraY = y;
            return true;
        }
        return false;
    }

    private void mover(int id, float x, float y) {
        if (id == punteroCamara) {
            camaraDX += x - camaraX;
            camaraDY += y - camaraY;
            camaraX = x;
            camaraY = y;
        }
        for (Control c : controles) {
            if (c.puntero != id) continue;
            c.dedoX = x;
            c.dedoY = y;
            // el stick flotante sigue al dedo si se pasa de su borde, como en los GTA de movil
            if (c.tipo == STICK_DINAMICO || (c.tipo == STICK && (c.origenX != c.cx || c.origenY != c.cy))) {
                float dx = x - c.origenX, dy = y - c.origenY, m = (float) Math.hypot(dx, dy), max = c.radio * 1.6f;
                if (m > max) { c.origenX = x - dx * max / m; c.origenY = y - dy * max / m; }
            }
        }
    }

    /** Una tecla del teclado para SDL, sostenida lo bastante para que el juego la lea en un fotograma. */
    private void tecla(int codigo) {
        try {
            org.libsdl.app.SDLActivity.onNativeKeyDown(codigo);
            postDelayed(() -> org.libsdl.app.SDLActivity.onNativeKeyUp(codigo), 120);
        } catch (UnsatisfiedLinkError e) { /* SDL aun no */ }
    }

    private void subir(int id) {
        if (id == punteroCamara) punteroCamara = -1;
        for (Control c : controles) {
            if (c.puntero != id) continue;
            c.puntero = -1;
            if (c.tipo == BOTON) c.hastaMs = System.currentTimeMillis() + PULSACION_MS;
        }
    }

    private void soltarTodo() {
        for (Control c : controles) { c.puntero = -1; c.hastaMs = 0; }
        punteroCamara = -1;
        camaraDX = camaraDY = 0;
    }

    // ---- el editor: arrastrar para mover; la barra para tamano, opacidad, camara, vibracion ----

    private void editar(MotionEvent ev, int accion) {
        int i = ev.getActionIndex();
        switch (accion) {
            case MotionEvent.ACTION_DOWN: {
                float x = ev.getX(i), y = ev.getY(i);
                for (int h = 0; h < herramientas.length; h++) {
                    if (herramientas[h].contains(x, y)) { herramienta(h); vibrar(); return; }
                }
                elegido = null;
                for (int k = controles.size() - 1; k >= 0; k--) {
                    Control c = controles.get(k);
                    if (c.hit.contains(x, y)) { elegido = c; break; }
                }
                if (elegido != null) {
                    vibrar();
                    punteroEdicion = ev.getPointerId(i);
                    edicionX = x;
                    edicionY = y;
                }
                break;
            }
            case MotionEvent.ACTION_MOVE:
                if (elegido == null || punteroEdicion < 0) break;
                int p = ev.findPointerIndex(punteroEdicion);
                if (p < 0) break;
                elegido.ajusteX += (ev.getX(p) - edicionX) / escala;
                elegido.ajusteY += (ev.getY(p) - edicionY) / escala;
                edicionX = ev.getX(p);
                edicionY = ev.getY(p);
                colocar();
                break;
            case MotionEvent.ACTION_UP:
            case MotionEvent.ACTION_CANCEL:
                punteroEdicion = -1;
                break;
        }
    }

    private void herramienta(int h) {
        switch (h) {
            case 0: case 1: {
                float paso = h == 0 ? -0.1f : 0.1f;
                if (elegido != null) elegido.ajusteEscala = limitar(elegido.ajusteEscala + paso, 0.5f, 2f);
                else tamano = limitar(tamano + paso, 0.6f, 1.6f);
                break;
            }
            case 2: opacidad = limitar(opacidad - 0.1f, 0.2f, 1f); break;
            case 3: opacidad = limitar(opacidad + 0.1f, 0.2f, 1f); break;
            case 4: sensibilidad = limitar(sensibilidad - 0.2f, 0.4f, 3f); break;
            case 5: sensibilidad = limitar(sensibilidad + 0.2f, 0.4f, 3f); break;
            case H_VIBRAR: vibrar = !vibrar; break;
            case H_DISENO: {
                List<String> temas = PersonalizacionControles.temas(getContext());
                int i = temas.indexOf(tema);
                tema = temas.get((i + 1) % temas.size());
                ajustes.edit().putString("tema", tema).apply();
                recargar(String.format(Textos.t(Textos.DISENO), tema));
                if (elegido != null) elegido = null;
                break;
            }
            case H_IMPORTAR:
                if (getContext() instanceof SaActivity) ((SaActivity) getContext()).importarControles();
                break;
            case H_RESTABLECER:
                if (elegido != null) {
                    elegido.ajusteX = elegido.ajusteY = 0;
                    elegido.ajusteEscala = 1;
                } else {
                    for (Control c : controles) { c.ajusteX = c.ajusteY = 0; c.ajusteEscala = 1; }
                    tamano = 1;
                }
                break;
            case H_LISTO: salirEditor(); break;
        }
        colocar();
    }

    private void salirEditor() {
        editando = false;
        elegido = null;
        punteroEdicion = -1;
        guardarAjustes();
    }

    private static float limitar(float v, float min, float max) { return Math.max(min, Math.min(max, v)); }

    // ---- cada fotograma: el contexto del juego y el estado al mando ----

    private void fotograma() {
        long ahora = System.currentTimeMillis();
        if (ahora - ultimoContexto > 150) {
            ultimoContexto = ahora;
            int contexto = 0;
            try {
                contexto = nativeContexto();
                int idioma = nativeIdioma();
                if (idioma >= 0 && idioma != Textos.idioma) { Textos.idioma = idioma; invalidate(); }
            } catch (UnsatisfiedLinkError e) { /* libmain.so aun no */ }
            cambiar(contexto > 0 && contexto < DISPOSICIONES.length ? DISPOSICIONES[contexto] : null);
        }
        Arrays.fill(ejes, 0);
        int botones = 0;
        if (!editando) {
            for (Control c : controles) {
                if (c.tipo == STICK || c.tipo == STICK_DINAMICO) {
                    if (c.puntero >= 0) stick(c);
                    continue;
                }
                if (c.tipo == CAMARA) continue;
                // "release": solo al levantar el dedo; el resto mientras esta abajo, y una pulsacion corta minima
                boolean pulsado = c.soltar ? c.puntero < 0 && c.hastaMs > ahora : c.puntero >= 0 || c.hastaMs > ahora;
                if (!pulsado) continue;
                switch (c.boton) {
                    case TECLA_ESC: break;  // ya se mando como tecla al pulsar
                    case ES_L2: ejes[GATILLO_L] = 1; break;
                    case ES_R2: ejes[GATILLO_R] = 1; break;
                    case STICK_ADELANTE: ejes[EJE_LY] = -1; break;
                    case STICK_ATRAS: ejes[EJE_LY] = 1; break;
                    default: botones |= 1 << c.boton;
                }
            }
            // camara: lo que se deslizo el dedo desde el fotograma anterior, como un stick derecho
            float k = 0.09f * sensibilidad / Math.max(1, escala);
            ejes[EJE_RX] = limitar(camaraDX * k, -1, 1);
            ejes[EJE_RY] = limitar(camaraDY * k, -1, 1);
        }
        camaraDX = camaraDY = 0;
        try { nativeEstado(ejes, botones); } catch (UnsatisfiedLinkError e) { /* libmain.so aun no */ }
        postOnAnimation(this::fotograma);
    }

    /** El stick: zona muerta y respuesta suave cerca del centro; a fondo, correr. */
    private void stick(Control c) {
        float alcance = c.radio * 1.1f;
        float x = (c.dedoX - c.origenX) / alcance, y = (c.dedoY - c.origenY) / alcance;
        float m = (float) Math.hypot(x, y);
        if (m < ZONA_MUERTA) return;
        float util = Math.min(1, (m - ZONA_MUERTA) / (1 - ZONA_MUERTA));
        float f = util / m;
        ejes[EJE_LX] = x * f;
        ejes[EJE_LY] = y * f;
    }

    // ---- dibujo ----

    @Override protected void onDraw(Canvas lienzo) {
        long ahora = System.currentTimeMillis();
        if (editando) lienzo.drawColor(0x99000000);
        for (Control c : controles) {
            boolean activo = c.puntero >= 0 || c.hastaMs > ahora;
            if (c.tipo == CAMARA) {
                // zona invisible; en el editor se ve su marco
                if (!editando) continue;
                pintura.setColorFilter(null);
                pintura.setStyle(Paint.Style.STROKE);
                pintura.setStrokeWidth(Math.max(1, 1.5f * escala));
                pintura.setColor(c == elegido ? acento : borde);
                lienzo.drawRoundRect(c.hit, 14 * escala, 14 * escala, pintura);
                pintura.setStyle(Paint.Style.FILL);
                continue;
            }
            float x = c.cx, y = c.cy;
            if ((c.tipo == STICK || c.tipo == STICK_DINAMICO) && c.puntero >= 0) { x = c.origenX; y = c.origenY; }
            boolean marcado = activo || (editando && c == elegido);
            if (c.completo) {
                dibujarCompleto(lienzo, c, x, y, activo);
                continue;
            }
            // como el Touch Lab: carcasa, borde y glifo del tema; en acento mientras se pulsa
            pintura.setColorFilter(null);
            pintura.setStyle(Paint.Style.FILL);
            pintura.setColor(marcado ? acento : carcasa);
            pintura.setAlpha(Math.round(marcado ? 235 : opacidad * 255));
            forma(lienzo, c, x, y, c.radio);
            pintura.setStyle(Paint.Style.STROKE);
            pintura.setStrokeWidth(Math.max(1, (editando && c == elegido ? 2.4f : 1.2f) * escala));
            pintura.setColor(marcado ? acento : borde);
            pintura.setAlpha(marcado ? 255 : Math.round(170 * Math.max(opacidad, 0.5f)));
            forma(lienzo, c, x, y, c.radio);
            pintura.setStyle(Paint.Style.FILL);
            int colorGlifo = marcado ? (Color.luminance(acento) >= .18f ? Color.BLACK : Color.WHITE) : glifo;
            if (c.icono != null) {
                pintura.setColor(Color.WHITE);
                pintura.setAlpha(Math.round(255 * Math.max(opacidad, marcado ? 1 : 0.4f)));
                pintura.setColorFilter(new PorterDuffColorFilter(colorGlifo, PorterDuff.Mode.SRC_IN));
                destino.set(x - c.radio, y - c.radio, x + c.radio, y + c.radio);
                lienzo.drawBitmap(c.icono, null, destino, pintura);
                pintura.setColorFilter(null);
            }
            if ((c.tipo == STICK || c.tipo == STICK_DINAMICO) && c.puntero >= 0) {
                float dx = c.dedoX - x, dy = c.dedoY - y, m = (float) Math.hypot(dx, dy);
                if (m > c.radio) { dx *= c.radio / m; dy *= c.radio / m; }
                pintura.setColor(colorGlifo);
                lienzo.drawCircle(x + dx * .62f, y + dy * .62f, c.radio * .26f, pintura);
            }
        }
        if (conEditor()) dibujarEditor(lienzo);
        if (aviso != null && ahora < avisoHasta) {
            lienzo.drawText(aviso, getWidth() / 2f, getHeight() - 30 * escala, texto);
            postInvalidateOnAnimation();
        }
        if (ahora < ultimoPulso()) postInvalidateOnAnimation();
    }

    /** Un boton del diseno nuevo: la imagen tal cual; pulsado, mas claro y un poco hundido. */
    private void dibujarCompleto(Canvas lienzo, Control c, float x, float y, boolean activo) {
        boolean stick = c.tipo == STICK || c.tipo == STICK_DINAMICO;
        float r = c.radio * (activo && !stick ? 0.93f : 1f);
        pintura.setStyle(Paint.Style.FILL);
        pintura.setColor(Color.WHITE);
        pintura.setAlpha(Math.round(255 * (activo ? 1 : opacidad)));
        pintura.setColorFilter(activo && !stick ? iluminar : null);
        // sin deformar: la imagen entra en el cuadrado del boton
        float w = c.icono.getWidth(), h = c.icono.getHeight(), k = Math.min(2 * r / w, 2 * r / h);
        destino.set(x - w * k / 2, y - h * k / 2, x + w * k / 2, y + h * k / 2);
        lienzo.drawBitmap(c.icono, null, destino, pintura);
        pintura.setColorFilter(null);
        if (editando && c == elegido) {
            pintura.setStyle(Paint.Style.STROKE);
            pintura.setStrokeWidth(Math.max(1, 2.4f * escala));
            pintura.setColor(acento);
            lienzo.drawCircle(x, y, c.radio * 1.04f, pintura);
            pintura.setStyle(Paint.Style.FILL);
        }
        if (stick && c.puntero >= 0) {
            float dx = c.dedoX - x, dy = c.dedoY - y, m = (float) Math.hypot(dx, dy);
            if (m > c.radio) { dx *= c.radio / m; dy *= c.radio / m; }
            float px = x + dx * .62f, py = y + dy * .62f, pr = c.radio * .42f;
            pintura.setAlpha(255);
            if (pomo != null) {
                destino.set(px - pr, py - pr, px + pr, py + pr);
                lienzo.drawBitmap(pomo, null, destino, pintura);
            } else {
                lienzo.drawCircle(px, py, c.radio * .26f, pintura);
            }
        }
    }

    private void dibujarEditor(Canvas lienzo) {
        if (!editando) {
            // el boton de editar, discreto arriba en el centro
            pintura.setColorFilter(null);
            pintura.setColor(carcasa);
            pintura.setAlpha(Math.round(opacidad * 200));
            lienzo.drawCircle(botonEditar.centerX(), botonEditar.centerY(), botonEditar.width() / 2, pintura);
            if (iconoEditar != null) {
                pintura.setColor(Color.WHITE);
                pintura.setAlpha(Math.round(255 * Math.max(opacidad, 0.5f)));
                pintura.setColorFilter(new PorterDuffColorFilter(glifo, PorterDuff.Mode.SRC_IN));
                lienzo.drawBitmap(iconoEditar, null, botonEditar, pintura);
                pintura.setColorFilter(null);
            }
            return;
        }
        float t = texto.getTextSize();
        lienzo.drawText(Textos.t(Textos.AYUDA), getWidth() / 2f, 50 * escala, texto);
        for (int h = 0; h < herramientas.length; h++) {
            RectF r = herramientas[h];
            pintura.setColorFilter(null);
            pintura.setStyle(Paint.Style.FILL);
            pintura.setColor(h == H_LISTO ? acento : carcasa);
            pintura.setAlpha(230);
            lienzo.drawRoundRect(r, 8 * escala, 8 * escala, pintura);
            pintura.setStyle(Paint.Style.STROKE);
            pintura.setStrokeWidth(Math.max(1, escala));
            pintura.setColor(borde);
            lienzo.drawRoundRect(r, 8 * escala, 8 * escala, pintura);
            pintura.setStyle(Paint.Style.FILL);
            String etiqueta = h == H_VIBRAR ? Textos.t(vibrar ? Textos.VIBRACION_SI : Textos.VIBRACION_NO)
                : h == H_DISENO ? String.format(Textos.t(Textos.DISENO), tema) : Textos.t(HERRAMIENTAS[h]);
            lienzo.drawText(etiqueta, r.centerX(), r.centerY() + t * 0.35f, texto);
        }
        String estado = String.format(Locale.ROOT, Textos.t(Textos.ESTADO),
            Math.round((elegido != null ? elegido.ajusteEscala : tamano) * 100), Math.round(opacidad * 100),
            Math.round(sensibilidad * 100)) + (elegido != null ? Textos.t(Textos.ELEGIDO) : "");
        lienzo.drawText(estado, getWidth() / 2f, 150 * escala, texto);
        lienzo.drawText(Textos.t(Textos.AYUDA_IMPORTAR), getWidth() / 2f, 170 * escala, texto);
    }

    private void forma(Canvas lienzo, Control c, float x, float y, float r) {
        if (!c.octogonal) {
            lienzo.drawCircle(x, y, r, pintura);
            return;
        }
        float corte = r * .49f;
        octogono.rewind();
        octogono.moveTo(x - corte, y - r);
        octogono.lineTo(x + corte, y - r);
        octogono.lineTo(x + r, y - corte);
        octogono.lineTo(x + r, y + corte);
        octogono.lineTo(x + corte, y + r);
        octogono.lineTo(x - corte, y + r);
        octogono.lineTo(x - r, y + corte);
        octogono.lineTo(x - r, y - corte);
        octogono.close();
        lienzo.drawPath(octogono, pintura);
    }

    private long ultimoPulso() {
        long m = 0;
        for (Control c : controles) m = Math.max(m, c.hastaMs);
        return m;
    }

    // ---- assets ----

    /** El boton completo del tema para un icono, o null si el diseno no lo tiene (entonces se usa el viejo). */
    private Bitmap completo(String id) {
        if (prefijoCompletos == null) return null;
        if (completos.containsKey(id)) return completos.get(id);
        Bitmap imagen = null;
        try (InputStream in = PersonalizacionControles.abrir(getContext(), prefijoCompletos + id + ".png")) {
            imagen = BitmapFactory.decodeStream(in);
        } catch (Exception e) {
            // no esta en este diseno
        }
        completos.put(id, imagen);
        return imagen;
    }

    private Bitmap icono(String id) throws Exception {
        if (iconos.containsKey(id)) return iconos.get(id);
        // un PNG del jugador con el nombre del icono (Controles/icons/<id>.png) manda sobre el de la app
        Bitmap imagen = PersonalizacionControles.iconoPropio(id);
        JSONObject spec = manifiesto.getJSONObject("icons").optJSONObject(id);
        if (imagen == null && spec != null) {
            try (InputStream in = PersonalizacionControles.abrir(getContext(), spec.getJSONObject("png").getString("256"))) {
                imagen = BitmapFactory.decodeStream(in);
            }
        }
        iconos.put(id, imagen);
        return imagen;
    }

    private JSONObject json(String ruta) throws Exception {
        try (InputStream in = PersonalizacionControles.abrir(getContext(), ruta);
             ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            byte[] buf = new byte[8192];
            for (int n; (n = in.read(buf)) >= 0;) out.write(buf, 0, n);
            return new JSONObject(out.toString(StandardCharsets.UTF_8.name()));
        }
    }
}
