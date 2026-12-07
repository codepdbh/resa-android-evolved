package org.resa.evolved;

import android.view.Surface;

/** Metodos nativos de libresa.so (engine/resa/source/port/android/Jni.cpp). */
final class Motor {
    static {
        System.loadLibrary("resa");
    }

    private Motor() {}

    /** Crea el hilo del juego con {@code rutaDatos} como carpeta actual. Solo la primera llamada cuenta. */
    static native void iniciar(String rutaDatos, String idioma);

    static native void superficieCreada(Surface superficie);

    /** Bloquea hasta que el hilo del juego suelta la superficie (como pide SurfaceHolder.Callback). */
    static native void superficieDestruida();

    /**
     * Estado de un mando con el formato de XINPUT_GAMEPAD. {@code fuente}: 0 mando fisico, 1 controles tactiles.
     * Gatillos 0..255; ejes -32768..32767 con la Y positiva hacia arriba.
     */
    static native void mando(int fuente, int botones, int gatilloIzq, int gatilloDer, int lx, int ly, int rx, int ry);

    static native void quitarMando(int fuente);

    static native void salir();
}
