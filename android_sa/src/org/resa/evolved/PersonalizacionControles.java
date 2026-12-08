package org.resa.evolved;

import android.content.ContentResolver;
import android.content.Context;
import android.database.Cursor;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.net.Uri;
import android.os.Environment;
import android.provider.OpenableColumns;
import android.util.Log;

import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

/**
 * Los controles del jugador: /sdcard/reSA/Controles, con la misma forma que assets/controls de la app.
 *   layouts/<disposicion>.json   sustituye una disposicion (on_foot, car...), con el formato del Touch Lab
 *   themes/<nombre>.json          un tema mas (glyph, shell, edge, accent, normal), elegible con "Diseño"
 *   icons/<icono>.png             sustituye un icono por su id (jump, sprint, stick_base...)
 *   png/256/<icono>.png, controls_manifest.json   como en la app, por si se quiere cambiar todo
 * Lo que hay ahi manda sobre lo de la app. "Importar" (en el editor) copia ahi un .zip con esa forma, o PNG y JSON
 * sueltos, que se colocan solos segun lo que son.
 */
final class PersonalizacionControles {
    private PersonalizacionControles() {}

    static File carpeta() {
        return new File(new File(Environment.getExternalStorageDirectory(), InicioActivity.CARPETA), "Controles");
    }

    /** Crea la carpeta con un LEEME la primera vez. */
    static void preparar() {
        File c = carpeta();
        for (String sub : new String[] {"layouts", "themes", "icons"}) new File(c, sub).mkdirs();
        File leeme = new File(c, "LEEME.txt");
        if (leeme.exists()) return;
        try (OutputStream out = new FileOutputStream(leeme)) {
            out.write(("reSA Android Evolved: tus controles tactiles\n\n"
                + "layouts/<disposicion>.json  sustituye una disposicion (on_foot, combat, car, motorcycle, bicycle,\n"
                + "                            boat, helicopter, plane, train, cutscenes), formato del Touch Lab\n"
                + "themes/<nombre>.json        un tema: {\"glyph\":\"#F1F5EE\",\"shell\":\"#1B201C\",\"edge\":\"#A2AE78\",\n"
                + "                            \"accent\":\"#83AC5F\",\"normal\":0.82}; se elige con Diseño en el editor\n"
                + "icons/<icono>.png           sustituye un icono (jump.png, sprint.png, accelerate.png...),\n"
                + "                            blanco sobre transparente, cuadrado\n\n"
                + "En el juego: boton de editar (arriba en el centro) > Importar, para traer un .zip con estas\n"
                + "carpetas o PNG/JSON sueltos. Restablecer en el editor vuelve a la posicion de la disposicion.\n")
                .getBytes(StandardCharsets.UTF_8));
        } catch (IOException e) {
            Log.w("reSA", "controles: no se pudo escribir el LEEME", e);
        }
    }

    /** Un recurso "controls/..." del jugador si lo hay, si no el de la app. */
    static InputStream abrir(Context contexto, String ruta) throws IOException {
        String relativa = ruta.startsWith("controls/") ? ruta.substring("controls/".length()) : ruta;
        File propio = new File(carpeta(), relativa);
        if (propio.isFile()) return new FileInputStream(propio);
        return contexto.getAssets().open(ruta);
    }

    static Bitmap iconoPropio(String id) {
        File f = new File(new File(carpeta(), "icons"), id + ".png");
        return f.isFile() ? BitmapFactory.decodeFile(f.getAbsolutePath()) : null;
    }

    /** Los temas: los de la app y los del jugador. */
    static List<String> temas(Context contexto) {
        List<String> lista = new ArrayList<>();
        try {
            for (String f : contexto.getAssets().list("controls/themes"))
                if (f.endsWith(".json")) lista.add(f.substring(0, f.length() - 5));
        } catch (IOException e) {
            lista.add("olive");
        }
        File[] propios = new File(carpeta(), "themes").listFiles();
        if (propios != null) {
            for (File f : propios) {
                String n = f.getName();
                if (n.endsWith(".json") && !lista.contains(n.substring(0, n.length() - 5)))
                    lista.add(n.substring(0, n.length() - 5));
            }
        }
        if (lista.isEmpty()) lista.add("olive");
        return lista;
    }

    /** Importa lo elegido en el selector de archivos; devuelve el resumen para el jugador. */
    static String importar(Context contexto, List<Uri> uris) {
        int archivos = 0;
        List<String> errores = new ArrayList<>();
        ContentResolver cr = contexto.getContentResolver();
        for (Uri uri : uris) {
            String nombre = nombre(cr, uri);
            try (InputStream in = cr.openInputStream(uri)) {
                if (in == null) throw new IOException("no se pudo abrir");
                String bajo = nombre.toLowerCase(Locale.ROOT);
                if (bajo.endsWith(".zip")) archivos += descomprimir(in);
                else if (colocar(nombre, leer(in))) archivos++;
                else errores.add(nombre);
            } catch (Exception e) {
                Log.w("reSA", "controles: importar " + nombre, e);
                errores.add(nombre);
            }
        }
        String r = String.format(Textos.t(Textos.IMPORTADOS), archivos);
        if (!errores.isEmpty()) r += String.format(Textos.t(Textos.NO_SE_PUDO), String.join(", ", errores));
        return r;
    }

    private static int descomprimir(InputStream in) throws IOException {
        int n = 0;
        File base = carpeta().getCanonicalFile();
        try (ZipInputStream zip = new ZipInputStream(in)) {
            for (ZipEntry e; (e = zip.getNextEntry()) != null;) {
                if (e.isDirectory()) continue;
                String ruta = e.getName().replace('\\', '/');
                // un zip hecho de la carpeta "controls" o "Controles" entera: sin ese primer nivel
                for (String pre : new String[] {"controls/", "Controles/"})
                    if (ruta.startsWith(pre)) ruta = ruta.substring(pre.length());
                byte[] datos = leer(zip);
                if (!ruta.contains("/")) {
                    if (colocar(ruta, datos)) n++;
                    continue;
                }
                File destino = new File(base, ruta).getCanonicalFile();
                // nada fuera de Controles (rutas con ..)
                if (!destino.getPath().startsWith(base.getPath() + File.separator)) continue;
                escribir(destino, datos);
                n++;
            }
        }
        return n;
    }

    /** Un archivo suelto, a su sitio segun lo que es. */
    private static boolean colocar(String nombre, byte[] datos) throws IOException {
        String bajo = nombre.toLowerCase(Locale.ROOT);
        String limpio = new File(nombre).getName();
        if (bajo.endsWith(".png")) {
            escribir(new File(new File(carpeta(), "icons"), limpio), datos);
            return true;
        }
        if (!bajo.endsWith(".json")) return false;
        try {
            JSONObject doc = new JSONObject(new String(datos, StandardCharsets.UTF_8));
            if (doc.has("controls") && doc.has("id")) {
                escribir(new File(new File(carpeta(), "layouts"), doc.getString("id") + ".json"), datos);
            } else if (doc.has("glyph") && doc.has("shell")) {
                escribir(new File(new File(carpeta(), "themes"), limpio), datos);
            } else if (doc.has("icons") && doc.has("controls")) {
                escribir(new File(carpeta(), "controls_manifest.json"), datos);
            } else {
                return false;
            }
            return true;
        } catch (Exception e) {
            return false;
        }
    }

    private static void escribir(File destino, byte[] datos) throws IOException {
        File dir = destino.getParentFile();
        if (dir != null) dir.mkdirs();
        try (OutputStream out = new FileOutputStream(destino)) {
            out.write(datos);
        }
    }

    private static byte[] leer(InputStream in) throws IOException {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        byte[] buf = new byte[16384];
        for (int n; (n = in.read(buf)) >= 0;) out.write(buf, 0, n);
        return out.toByteArray();
    }

    private static String nombre(ContentResolver cr, Uri uri) {
        try (Cursor c = cr.query(uri, new String[] {OpenableColumns.DISPLAY_NAME}, null, null, null)) {
            if (c != null && c.moveToFirst()) return c.getString(0);
        } catch (Exception e) {
            // sin nombre
        }
        String ultimo = uri.getLastPathSegment();
        return ultimo != null ? ultimo : "archivo";
    }
}
