package org.resa.evolved;

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.provider.Settings;
import android.view.InputDevice;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.SurfaceHolder;
import android.view.SurfaceView;
import android.view.View;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.view.WindowManager;
import android.widget.TextView;

import java.io.File;
import java.util.Locale;

/**
 * Activity del juego: una SurfaceView a pantalla completa que el hilo del juego (nativo) usa con EGL, y el mando
 * fisico hacia el mando virtual. Los datos del juego estan en la memoria interna, carpeta reSA.
 */
public final class JuegoActivity extends Activity implements SurfaceHolder.Callback {
    private static final String CARPETA = "reSA";

    // Bits de XINPUT_GAMEPAD
    private static final int ARRIBA = 0x0001, ABAJO = 0x0002, IZQUIERDA = 0x0004, DERECHA = 0x0008;
    private static final int START = 0x0010, BACK = 0x0020, L3 = 0x0040, R3 = 0x0080, LB = 0x0100, RB = 0x0200;
    private static final int A = 0x1000, B = 0x2000, X = 0x4000, Y = 0x8000;

    private int botones;
    private float lx, ly, rx, ry, gatilloIzq, gatilloDer, crucetaX, crucetaY;
    private boolean iniciado;

    @Override
    protected void onCreate(Bundle estado) {
        super.onCreate(estado);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        if (Build.VERSION.SDK_INT >= 28) {
            getWindow().getAttributes().layoutInDisplayCutoutMode =
                WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES;
        }
        if (!hayAccesoArchivos()) {
            pedirAccesoArchivos();
            return;
        }
        arrancar();
    }

    @Override
    protected void onResume() {
        super.onResume();
        ocultarBarras();
        if (!iniciado && hayAccesoArchivos()) arrancar();
    }

    private void arrancar() {
        File datos = new File(Environment.getExternalStorageDirectory(), CARPETA);
        if (!new File(datos, "gta_sa.exe").isFile() || !new File(datos, "models").isDirectory()) {
            TextView aviso = new TextView(this);
            aviso.setPadding(48, 48, 48, 48);
            aviso.setTextSize(18);
            aviso.setText("No se encuentran los datos del juego en " + datos.getAbsolutePath()
                + ".\nCopia ahi la carpeta de GTA San Andreas (gta_sa.exe, models, data, audio, anim, text...).");
            setContentView(aviso);
            return;
        }
        iniciado = true;
        SurfaceView vista = new SurfaceView(this);
        vista.getHolder().addCallback(this);
        vista.setFocusable(true);
        vista.setFocusableInTouchMode(true);
        setContentView(vista);
        vista.requestFocus();
        ocultarBarras();
        Motor.iniciar(datos.getAbsolutePath(), Locale.getDefault().getLanguage());
    }

    private boolean hayAccesoArchivos() {
        return Build.VERSION.SDK_INT < 30 || Environment.isExternalStorageManager();
    }

    private void pedirAccesoArchivos() {
        try {
            startActivity(new Intent(Settings.ACTION_MANAGE_APP_ALL_FILES_ACCESS_PERMISSION,
                Uri.parse("package:" + getPackageName())));
        } catch (RuntimeException e) {
            startActivity(new Intent(Settings.ACTION_MANAGE_ALL_FILES_ACCESS_PERMISSION));
        }
    }

    private void ocultarBarras() {
        if (Build.VERSION.SDK_INT >= 30) {
            WindowInsetsController c = getWindow().getInsetsController();
            if (c != null) {
                c.hide(WindowInsets.Type.systemBars());
                c.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
            }
        } else {
            getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_FULLSCREEN
                | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY);
        }
    }

    // --- superficie ---

    @Override
    public void surfaceCreated(SurfaceHolder holder) {
        Motor.superficieCreada(holder.getSurface());
    }

    @Override
    public void surfaceChanged(SurfaceHolder holder, int formato, int ancho, int alto) {}

    @Override
    public void surfaceDestroyed(SurfaceHolder holder) {
        Motor.superficieDestruida();
    }

    @Override
    protected void onDestroy() {
        if (iniciado && isFinishing()) Motor.salir();
        super.onDestroy();
    }

    // --- mando fisico ---

    private static boolean esMando(int fuente) {
        return (fuente & InputDevice.SOURCE_GAMEPAD) == InputDevice.SOURCE_GAMEPAD
            || (fuente & InputDevice.SOURCE_JOYSTICK) == InputDevice.SOURCE_JOYSTICK
            || (fuente & InputDevice.SOURCE_DPAD) == InputDevice.SOURCE_DPAD;
    }

    private static int boton(int codigo) {
        switch (codigo) {
            case KeyEvent.KEYCODE_BUTTON_A: return A;
            case KeyEvent.KEYCODE_BUTTON_B: return B;
            case KeyEvent.KEYCODE_BUTTON_X: return X;
            case KeyEvent.KEYCODE_BUTTON_Y: return Y;
            case KeyEvent.KEYCODE_BUTTON_L1: return LB;
            case KeyEvent.KEYCODE_BUTTON_R1: return RB;
            case KeyEvent.KEYCODE_BUTTON_THUMBL: return L3;
            case KeyEvent.KEYCODE_BUTTON_THUMBR: return R3;
            case KeyEvent.KEYCODE_BUTTON_START: return START;
            case KeyEvent.KEYCODE_BUTTON_SELECT: return BACK;
            case KeyEvent.KEYCODE_DPAD_UP: return ARRIBA;
            case KeyEvent.KEYCODE_DPAD_DOWN: return ABAJO;
            case KeyEvent.KEYCODE_DPAD_LEFT: return IZQUIERDA;
            case KeyEvent.KEYCODE_DPAD_RIGHT: return DERECHA;
            default: return 0;
        }
    }

    @Override
    public boolean dispatchKeyEvent(KeyEvent e) {
        int b = boton(e.getKeyCode());
        if (b != 0 && esMando(e.getSource())) {
            if (e.getAction() == KeyEvent.ACTION_DOWN) botones |= b;
            else if (e.getAction() == KeyEvent.ACTION_UP) botones &= ~b;
            publicarMando();
            return true;
        }
        return super.dispatchKeyEvent(e);
    }

    @Override
    public boolean dispatchGenericMotionEvent(MotionEvent e) {
        if (esMando(e.getSource()) && e.getAction() == MotionEvent.ACTION_MOVE) {
            lx = e.getAxisValue(MotionEvent.AXIS_X);
            ly = e.getAxisValue(MotionEvent.AXIS_Y);
            rx = e.getAxisValue(MotionEvent.AXIS_Z);
            ry = e.getAxisValue(MotionEvent.AXIS_RZ);
            gatilloIzq = Math.max(e.getAxisValue(MotionEvent.AXIS_LTRIGGER), e.getAxisValue(MotionEvent.AXIS_BRAKE));
            gatilloDer = Math.max(e.getAxisValue(MotionEvent.AXIS_RTRIGGER), e.getAxisValue(MotionEvent.AXIS_GAS));
            crucetaX = e.getAxisValue(MotionEvent.AXIS_HAT_X);
            crucetaY = e.getAxisValue(MotionEvent.AXIS_HAT_Y);
            publicarMando();
            return true;
        }
        return super.dispatchGenericMotionEvent(e);
    }

    private static int eje(float v) {
        return Math.max(-32768, Math.min(32767, Math.round(v * 32767f)));
    }

    private void publicarMando() {
        int b = botones;
        if (crucetaX < -0.5f) b |= IZQUIERDA;
        if (crucetaX > 0.5f) b |= DERECHA;
        if (crucetaY < -0.5f) b |= ARRIBA;
        if (crucetaY > 0.5f) b |= ABAJO;
        // Android da la Y positiva hacia abajo; XInput hacia arriba.
        Motor.mando(0, b, Math.round(gatilloIzq * 255f), Math.round(gatilloDer * 255f), eje(lx), eje(-ly), eje(rx), eje(-ry));
    }
}
