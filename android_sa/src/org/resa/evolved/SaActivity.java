package org.resa.evolved;

import android.content.Intent;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.view.ViewGroup;
import android.view.WindowManager;

import org.libsdl.app.SDLActivity;

import java.io.File;
import java.util.ArrayList;
import java.util.List;

/**
 * El juego: SDLActivity de SDL2 (ventana, GL ES, entrada, audio y ciclo de vida) sobre libmain.so, el motor de
 * sa_modern. Los argumentos le dicen donde estan los datos del juego.
 */
public final class SaActivity extends SDLActivity {
    @Override
    protected void onCreate(Bundle estado) {
        super.onCreate(estado);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        if (Build.VERSION.SDK_INT >= 28) {
            // pantalla completa tambien bajo el notch: el juego usa todo el ancho (panoramica)
            getWindow().getAttributes().layoutInDisplayCutoutMode =
                WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES;
        }
        // el mando tactil, encima de la superficie del juego
        if (mLayout != null) {
            mando = new MandoTactil(this);
            mLayout.addView(mando, new ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        }
    }

    private static final int PEDIR_CONTROLES = 4701;
    private MandoTactil mando;

    /** El editor de controles: elegir un .zip, PNG o JSON para importar (PersonalizacionControles). */
    void importarControles() {
        Intent pedir = new Intent(Intent.ACTION_OPEN_DOCUMENT);
        pedir.addCategory(Intent.CATEGORY_OPENABLE);
        pedir.setType("*/*");
        pedir.putExtra(Intent.EXTRA_MIME_TYPES, new String[] {
            "application/zip", "application/x-zip-compressed", "image/png", "application/json", "text/plain",
            "application/octet-stream",
        });
        pedir.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true);
        try {
            startActivityForResult(pedir, PEDIR_CONTROLES);
        } catch (Exception e) {
            if (mando != null) mando.recargar(Textos.t(Textos.SIN_SELECTOR));
        }
    }

    @Override
    protected void onActivityResult(int peticion, int resultado, Intent datos) {
        super.onActivityResult(peticion, resultado, datos);
        if (peticion != PEDIR_CONTROLES || mando == null) return;
        List<Uri> uris = new ArrayList<>();
        if (resultado == RESULT_OK && datos != null) {
            if (datos.getClipData() != null) {
                for (int i = 0; i < datos.getClipData().getItemCount(); i++) uris.add(datos.getClipData().getItemAt(i).getUri());
            } else if (datos.getData() != null) {
                uris.add(datos.getData());
            }
        }
        mando.recargar(uris.isEmpty() ? Textos.t(Textos.NADA_IMPORTADO) : PersonalizacionControles.importar(this, uris));
    }

    @Override
    protected String[] getLibraries() {
        return new String[] { "c++_shared", "SDL2", "main" };
    }

    @Override
    protected String[] getArguments() {
        File datos = new File(Environment.getExternalStorageDirectory(), InicioActivity.CARPETA);
        return new String[] { "--data", datos.getAbsolutePath() };
    }
}
