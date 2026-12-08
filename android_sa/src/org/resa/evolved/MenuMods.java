package org.resa.evolved;

import android.app.Activity;
import android.app.AlertDialog;
import android.graphics.Color;
import android.graphics.Typeface;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import java.io.BufferedReader;
import java.io.File;
import java.io.FileInputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

/**
 * La lista de mods CLEO: los archivos de la carpeta cleo y lo que el motor dice de ellos en logs/mods.txt (cleo.cpp lo
 * escribe cada 2 s en partida): en marcha, terminado, parado por una orden que falta, plugin de Windows que no puede
 * funcionar, o aun sin arrancar.
 */
final class MenuMods {
    private MenuMods() {}

    private static final int VERDE = 0xFF6FD08C, GRIS = 0xFFA0A0A0, ROJO = 0xFFFF7A6B, AMARILLO = 0xFFF2C230;

    /** Una linea de mods.txt: archivo, tipo, en marcha, veces arrancado, error. */
    private static final class Estado {
        String tipo = "";
        int activos, arranques;
        String error = "";
    }

    private static boolean esScript(String n) {
        String l = n.toLowerCase(Locale.ROOT);
        return l.endsWith(".cs") || l.endsWith(".csa");
    }

    private static boolean esPlugin(String n) {
        String l = n.toLowerCase(Locale.ROOT);
        return l.endsWith(".asi") || l.endsWith(".dll") || l.endsWith(".cleo");
    }

    private static Map<String, Estado> leerEstados() {
        Map<String, Estado> estados = new LinkedHashMap<>();
        File f = new File(InformeFallos.carpeta(), "mods.txt");
        if (!f.isFile()) return estados;
        try (BufferedReader r = new BufferedReader(new InputStreamReader(new FileInputStream(f),
                                                                           StandardCharsets.UTF_8))) {
            for (String linea; (linea = r.readLine()) != null;) {
                String[] c = linea.split("\t", -1);
                if (c.length < 5) continue;
                Estado e = new Estado();
                e.tipo = c[1];
                try {
                    e.activos = Integer.parseInt(c[2]);
                    e.arranques = Integer.parseInt(c[3]);
                } catch (NumberFormatException ignorado) {
                }
                e.error = c[4];
                estados.put(c[0].toLowerCase(Locale.ROOT), e);
            }
        } catch (Exception ignorado) {
        }
        return estados;
    }

    static void mostrar(Activity actividad) {
        File carpeta = new File(new File(android.os.Environment.getExternalStorageDirectory(), InicioActivity.CARPETA),
                                "cleo");
        Map<String, Estado> estados = leerEstados();

        // los de la carpeta (scripts y plugins) y despues los que arrancaron otros scripts
        List<String> nombres = new ArrayList<>();
        String[] archivos = carpeta.list();
        if (archivos != null) {
            for (String n : archivos)
                if (esScript(n) || esPlugin(n)) nombres.add(n);
        }
        Collections.sort(nombres, String.CASE_INSENSITIVE_ORDER);
        // los que arrancaron otros scripts y los de los mods de modloader
        for (Map.Entry<String, Estado> e : estados.entrySet()) {
            if ("plugin".equals(e.getValue().tipo)) continue;
            boolean esta = false;
            for (String n : nombres) esta |= n.equalsIgnoreCase(e.getKey());
            if (!esta) nombres.add(nombreReal(carpeta, e.getKey()));
        }

        float d = actividad.getResources().getDisplayMetrics().density;
        LinearLayout lista = new LinearLayout(actividad);
        lista.setOrientation(LinearLayout.VERTICAL);
        int margen = (int) (20 * d);
        lista.setPadding(margen, (int) (8 * d), margen, (int) (8 * d));

        int enMarcha = 0, parados = 0, noCompatibles = 0;
        List<TextView[]> filas = new ArrayList<>();
        for (String n : nombres) {
            Estado e = estados.get(n.toLowerCase(Locale.ROOT));
            String texto;
            int color;
            if (esPlugin(n)) {
                texto = Textos.t(Textos.MOD_PLUGIN);
                color = ROJO;
                noCompatibles++;
            } else if (e == null) {
                texto = Textos.t(Textos.MOD_SIN_ARRANCAR);
                color = GRIS;
            } else if (e.error.startsWith("orden:")) {
                texto = String.format(Textos.t(Textos.MOD_PARADO), e.error.substring(6));
                color = AMARILLO;
                parados++;
            } else if (e.error.equals("lectura")) {
                texto = Textos.t(Textos.MOD_NO_LEIDO);
                color = ROJO;
                parados++;
            } else if (e.activos > 0) {
                texto = e.activos > 1 ? String.format(Textos.t(Textos.MOD_EN_MARCHA_N), e.activos)
                                      : Textos.t(Textos.MOD_EN_MARCHA);
                color = VERDE;
                enMarcha++;
            } else {
                texto = Textos.t(Textos.MOD_TERMINADO);
                color = GRIS;
            }
            if (e != null && "hijo".equals(e.tipo)) texto += " · " + Textos.t(Textos.MOD_HIJO);

            TextView nombre = new TextView(actividad);
            nombre.setText(n);
            nombre.setTextColor(Color.WHITE);
            nombre.setTextSize(16);
            nombre.setTypeface(Typeface.DEFAULT_BOLD);
            nombre.setPadding(0, (int) (10 * d), 0, 0);
            TextView estado = new TextView(actividad);
            estado.setText(texto);
            estado.setTextColor(color);
            estado.setTextSize(14);
            filas.add(new TextView[] { nombre, estado });
        }

        lista.addView(cabecera(actividad, String.format(Textos.t(Textos.MODS_TITULO), carpeta.getAbsolutePath()), d));
        TextView resumen = new TextView(actividad);
        resumen.setTextColor(GRIS);
        resumen.setTextSize(14);
        resumen.setText(nombres.isEmpty() ? Textos.t(Textos.MOD_NINGUNO)
                        : String.format(Textos.t(Textos.MOD_RESUMEN), enMarcha, parados, noCompatibles));
        lista.addView(resumen);
        for (TextView[] f : filas) {
            lista.addView(f[0]);
            lista.addView(f[1]);
        }
        modloader(actividad, lista, d);

        ScrollView desplazable = new ScrollView(actividad);
        desplazable.addView(lista);
        new AlertDialog.Builder(actividad, android.R.style.Theme_DeviceDefault_Dialog_Alert)
            .setTitle(Textos.t(Textos.MODS))
            .setView(desplazable)
            .setPositiveButton(Textos.t(Textos.CERRAR), null)
            .show();
    }

    private static TextView cabecera(Activity actividad, String texto, float d) {
        TextView t = new TextView(actividad);
        t.setText(texto);
        t.setTextColor(AMARILLO);
        t.setTextSize(15);
        t.setTypeface(Typeface.DEFAULT_BOLD);
        t.setPadding(0, (int) (14 * d), 0, (int) (2 * d));
        return t;
    }

    /** La seccion de modloader: cada mod con lo que carga (logs/modloader.txt, de modloader.cpp al abrir el juego). */
    private static void modloader(Activity actividad, LinearLayout lista, float d) {
        File carpeta = new File(new File(android.os.Environment.getExternalStorageDirectory(), InicioActivity.CARPETA),
                                "modloader");
        lista.addView(cabecera(actividad, String.format(Textos.t(Textos.MODLOADER), carpeta.getAbsolutePath()), d));
        List<String[]> mods = new ArrayList<>();
        File f = new File(InformeFallos.carpeta(), "modloader.txt");
        if (f.isFile()) {
            try (BufferedReader r = new BufferedReader(new InputStreamReader(new FileInputStream(f),
                                                                               StandardCharsets.UTF_8))) {
                for (String linea; (linea = r.readLine()) != null;) {
                    String[] c = linea.split("	", -1);
                    if (c.length >= 4) mods.add(c);
                }
            } catch (Exception ignorado) {
            }
        }
        TextView aviso = new TextView(actividad);
        aviso.setTextColor(GRIS);
        aviso.setTextSize(14);
        aviso.setText(mods.isEmpty() ? Textos.t(Textos.ML_NINGUNO) : Textos.t(Textos.ML_REINICIO));
        lista.addView(aviso);
        for (String[] c : mods) {
            TextView nombre = new TextView(actividad);
            nombre.setText(c[0]);
            nombre.setTextColor(Color.WHITE);
            nombre.setTextSize(16);
            nombre.setTypeface(Typeface.DEFAULT_BOLD);
            nombre.setPadding(0, (int) (10 * d), 0, 0);
            TextView estado = new TextView(actividad);
            int modelos = 0, datos = 0, scripts = 0;
            try {
                modelos = Integer.parseInt(c[1]);
                datos = Integer.parseInt(c[2]);
                scripts = Integer.parseInt(c[3]);
            } catch (NumberFormatException ignorado) {
            }
            estado.setText(String.format(Textos.t(Textos.ML_RESUMEN), modelos, datos, scripts));
            estado.setTextColor(modelos + datos + scripts > 0 ? VERDE : GRIS);
            estado.setTextSize(14);
            lista.addView(nombre);
            lista.addView(estado);
        }
    }

    /** El nombre con sus mayusculas, si el archivo esta en la carpeta. */
    private static String nombreReal(File carpeta, String minusculas) {
        String[] archivos = carpeta.list();
        if (archivos != null) {
            for (String n : archivos)
                if (n.equalsIgnoreCase(minusculas)) return n;
        }
        return minusculas;
    }
}
