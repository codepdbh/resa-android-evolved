package org.touchlab.evolved;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.content.pm.ApplicationInfo;
import android.content.res.ColorStateList;
import android.graphics.Color;
import android.graphics.Insets;
import android.hardware.input.InputManager;
import android.os.Build;
import android.os.Bundle;
import android.text.InputFilter;
import android.text.InputType;
import android.util.Log;
import android.view.Gravity;
import android.view.View;
import android.view.WindowInsets;
import android.widget.ArrayAdapter;
import android.widget.Button;
import android.widget.CheckBox;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.SeekBar;
import android.widget.ScrollView;
import android.widget.Spinner;
import android.widget.TextView;
import android.widget.AdapterView;

import org.json.JSONException;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

public final class MainActivity extends Activity implements InputManager.InputDeviceListener {
    private static final int IMPORT = 11, EXPORT = 12;
    private static final int SURFACE = 0xff1b241e, TEXT = 0xffeaf2e6, MUTED = 0xffafc0a7;
    private TouchSurface touch;
    private TextView status;
    private Button edit, grow, shrink, adjust;
    private boolean spanish;
    private boolean selfTest;

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        spanish = "es".equals(getResources().getConfiguration().getLocales().get(0).getLanguage());
        selfTest = (getApplicationInfo().flags & ApplicationInfo.FLAG_DEBUGGABLE) != 0 &&
            getIntent().getBooleanExtra("self_test", false);
        if (selfTest && NativeInput.test()) Log.i("TouchLab", "NATIVE_SELF_TEST_PASS");
        try {
            setup(new Profiles(getAssets()), state == null ? "on_foot" : state.getString("profile", "on_foot"));
        } catch (IOException | JSONException error) {
            TextView failure = new TextView(this);
            failure.setText(t("Error de recursos", "Asset error") + "\n" + error);
            setContentView(failure);
            Log.e("TouchLab", "Unable to load profiles", error);
        }
    }

    private void setup(Profiles profiles, String currentProfile) {
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(SURFACE);
        root.setOnApplyWindowInsetsListener((view, insets) -> {
            if (Build.VERSION.SDK_INT >= 30) {
                Insets safe = insets.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout());
                root.setPadding(safe.left, safe.top, safe.right, safe.bottom);
                return WindowInsets.CONSUMED;
            }
            return insets;
        });
        LinearLayout bar = new LinearLayout(this);
        bar.setGravity(Gravity.CENTER_VERTICAL);
        bar.setPadding(dp(9), 0, dp(9), 0);
        status = text(t("Mueve el marcador o prueba una acción", "Move the marker or test an action"), 13, MUTED);
        status.setGravity(Gravity.CENTER_VERTICAL);
        status.setPadding(dp(16), 0, dp(16), 0);
        touch = new TouchSurface(this, profiles, message -> status.setText(message), selfTest);
        if (profiles.layouts.containsKey(currentProfile) && !touch.context.equals(currentProfile)) {
            touch.selectProfile(currentProfile);
        }

        Spinner profile = new Spinner(this, Spinner.MODE_DIALOG);
        profile.setContentDescription(t("Perfil táctil", "Touch profile"));
        profile.setAdapter(new ArrayAdapter<>(this, android.R.layout.simple_spinner_dropdown_item, profiles.labels));
        profile.setSelection(Math.max(0, profiles.ids.indexOf(currentProfile)));
        profile.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener() {
            @Override public void onItemSelected(AdapterView<?> parent, View view, int pos, long id) {
                touch.selectProfile(profiles.ids.get(pos));
                touch.requestFocus();
            }
            @Override public void onNothingSelected(AdapterView<?> parent) {}
        });
        bar.addView(profile, new LinearLayout.LayoutParams(0, dp(44), 1));

        Button variant = button(t("Variante", "Variant"), () -> {
            touch.variant = !touch.variant;
            touch.selectProfile(touch.context);
            status.setText(touch.variant ? t("Capacidades alternativas", "Alternate capabilities") :
                t("Capacidades predeterminadas", "Default capabilities"));
        });
        edit = button(t("Editar", "Edit"), () -> {
            touch.toggleEditor();
            refreshEditor();
        });
        grow = button("+", () -> touch.resize(1.1f));
        grow.setContentDescription(t("Aumentar tamaño", "Increase control size"));
        shrink = button("−", () -> touch.resize(.9f));
        shrink.setContentDescription(t("Reducir tamaño", "Decrease control size"));
        adjust = button(t("Ajustar", "Adjust"), this::adjustControl);
        adjust.setContentDescription(t("Ajustar el control seleccionado", "Adjust the selected control"));
        Button options = button(t("Opciones", "Options"), this::options);
        for (Button control : Arrays.asList(variant, edit, shrink, grow, adjust, options)) bar.addView(control);

        root.addView(bar, new LinearLayout.LayoutParams(-1, dp(50)));
        root.addView(touch, new LinearLayout.LayoutParams(-1, 0, 1));
        root.addView(status, new LinearLayout.LayoutParams(-1, dp(28)));
        refreshEditor();
        setContentView(root);
        root.requestApplyInsets();
        touch.requestFocus();
        if (selfTest) {
            touch.addOnLayoutChangeListener(new View.OnLayoutChangeListener() {
                @Override public void onLayoutChange(View view, int left, int top, int right, int bottom,
                    int oldLeft, int oldTop, int oldRight, int oldBottom) {
                    touch.removeOnLayoutChangeListener(this);
                    touch.post(() -> {
                        touch.testAndroidEvents();
                        Log.i("TouchLab", "ANDROID_EVENT_SELF_TEST_PASS");
                    });
                }
            });
        }
    }

    private void refreshEditor() {
        edit.setText(touch.editing ? t("Listo", "Done") : t("Editar", "Edit"));
        int visibility = touch.editing ? View.VISIBLE : View.GONE;
        grow.setVisibility(visibility);
        shrink.setVisibility(visibility);
        adjust.setVisibility(visibility);
        if (touch.editing) status.setText(t("Selecciona y arrastra un control", "Select and drag a control"));
    }

    private void options() {
        String[] items = {t("Apariencia y sensibilidad", "Appearance and sensitivity"),
            t("Restablecer este perfil", "Reset this profile"), t("Exportar perfil JSON", "Export JSON profile"),
            t("Importar perfil JSON", "Import JSON profile"), t("Diagnósticos", "Diagnostics")};
        new AlertDialog.Builder(this).setTitle(t("Opciones", "Options")).setItems(items, (dialog, item) -> {
            switch (item) {
                case 0: preferences(); break;
                case 1: touch.resetLayout(); status.setText(t("Perfil restablecido", "Profile reset")); break;
                case 2: selectDocument(true); break;
                case 3: selectDocument(false); break;
                case 4: diagnostics(); break;
                default: break;
            }
        }).show();
    }

    private void adjustControl() {
        Profiles.Control control = touch.selectedControl();
        if (control == null) {
            status.setText(t("Selecciona primero un control", "Select a control first"));
            return;
        }
        ControlAdjustment current = control.adjustment;
        LinearLayout panel = settingsPanel();
        CheckBox hidden = check(panel, t("Ocultar al jugar", "Hide while playing"), current.hidden);
        SeekBar opacity = slider(panel, t("Opacidad del fondo", "Background opacity"), 80, current.opacity - 20);
        EditText tint = field(panel, t("Color de acento hexadecimal", "Hex accent color"), "#83AC5F", current.tint);
        tint.setFilters(new InputFilter[]{new InputFilter.LengthFilter(7)});
        EditText gain = ControlAdjustment.canChangeGain(control.kind)
            ? numberField(panel, t("Sensibilidad de 0,25 a 2", "Sensitivity from 0.25 to 2"), current.sensitivity) : null;
        EditText deadZone = ControlAdjustment.canChangeDeadZone(control.kind)
            ? numberField(panel, t("Zona muerta de 0 a 0,40", "Dead zone from 0 to 0.40"), current.deadZone) : null;
        String[] axes = {t("Predeterminado", "Default"), t("Normal", "Normal"), t("Invertido", "Inverted")};
        Spinner invertX = ControlAdjustment.canInvertX(control.kind)
            ? choice(panel, t("Eje X", "X axis"), axes, axisSelection(current.invertX)) : null;
        Spinner invertY = ControlAdjustment.canInvertY(control.kind)
            ? choice(panel, t("Eje Y", "Y axis"), axes, axisSelection(current.invertY)) : null;
        Spinner stick = ControlAdjustment.canChangeStick(control.kind) ? choice(panel, t("Tipo de joystick", "Stick type"),
            new String[]{t("Del perfil", "Profile default"), t("Fijo", "Fixed"), t("Dinámico", "Dynamic")},
            current.stick == null ? 0 : current.stick.equals("fixed") ? 1 : 2) : null;
        TextView error = text("", 13, 0xffffaa9b);
        panel.addView(error);
        error.setVisibility(View.GONE);
        AlertDialog dialog = new AlertDialog.Builder(this).setTitle(control.label).setView(scroll(panel))
            .setNegativeButton(android.R.string.cancel, null).setNeutralButton(t("Restablecer", "Reset"), null)
            .setPositiveButton(android.R.string.ok, null).create();
        dialog.show();
        dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(view -> {
            try {
                ControlAdjustment geometry = control.adjustment;
                JSONObject value = new JSONObject().put("x", geometry.x).put("y", geometry.y).put("scale", geometry.scale)
                    .put("hidden", hidden.isChecked()).put("opacity", opacity.getProgress() + 20);
                String color = tint.getText().toString().trim();
                if (!color.isEmpty()) value.put("tint", color);
                putNumber(value, "sensitivity", gain);
                putNumber(value, "dead_zone", deadZone);
                putAxis(value, "invert_x", invertX);
                putAxis(value, "invert_y", invertY);
                if (stick != null && stick.getSelectedItemPosition() != 0) {
                    value.put("stick", stick.getSelectedItemPosition() == 1 ? "fixed" : "dynamic");
                }
                touch.updateControl(control, ControlAdjustment.parse(value, control.kind, ProfileDocument.VERSION));
                dialog.dismiss();
            } catch (JSONException | NumberFormatException failure) {
                error.setText(t("Revisa el valor ingresado", "Check the entered value") + " · " + failure.getMessage());
                error.setVisibility(View.VISIBLE);
            }
        });
        dialog.getButton(AlertDialog.BUTTON_NEUTRAL).setOnClickListener(view -> {
            try {
                touch.updateControl(control, ControlAdjustment.DEFAULT);
                dialog.dismiss();
            } catch (JSONException failure) {
                error.setText(t("La posición original se solapa con otro control", "The original position overlaps another control"));
                error.setVisibility(View.VISIBLE);
            }
        });
    }

    private static void putNumber(JSONObject value, String name, EditText input) throws JSONException {
        if (input == null) return;
        String raw = input.getText().toString().trim();
        if (!raw.isEmpty()) value.put(name, Double.parseDouble(raw.replace(',', '.')));
    }

    private static void putAxis(JSONObject value, String name, Spinner input) throws JSONException {
        if (input != null && input.getSelectedItemPosition() > 0) value.put(name, input.getSelectedItemPosition() == 2);
    }

    private static int axisSelection(Boolean axis) { return axis == null ? 0 : axis ? 2 : 1; }

    private EditText numberField(LinearLayout panel, String label, Float value) {
        EditText input = field(panel, label, t("Predeterminado si lo dejas vacío", "Blank uses the default"),
            value == null ? null : Float.toString(value));
        input.setInputType(InputType.TYPE_CLASS_NUMBER | InputType.TYPE_NUMBER_FLAG_DECIMAL);
        return input;
    }

    private EditText field(LinearLayout panel, String label, String hint, String value) {
        TextView title = text(label, 14, Color.WHITE);
        EditText input = new EditText(this);
        input.setId(View.generateViewId());
        title.setLabelFor(input.getId());
        input.setSingleLine(true);
        input.setHint(hint);
        input.setText(value);
        panel.addView(title);
        panel.addView(input);
        return input;
    }

    private Spinner choice(LinearLayout panel, String label, String[] values, int selected) {
        panel.addView(text(label, 14, Color.WHITE));
        Spinner spinner = new Spinner(this, Spinner.MODE_DROPDOWN);
        spinner.setContentDescription(label);
        spinner.setAdapter(new ArrayAdapter<>(this, android.R.layout.simple_spinner_dropdown_item, values));
        spinner.setSelection(selected);
        panel.addView(spinner);
        return spinner;
    }

    private LinearLayout settingsPanel() {
        LinearLayout panel = new LinearLayout(this);
        panel.setOrientation(LinearLayout.VERTICAL);
        panel.setPadding(dp(20), dp(12), dp(20), dp(8));
        return panel;
    }

    private ScrollView scroll(LinearLayout panel) {
        ScrollView scroll = new ScrollView(this);
        scroll.addView(panel);
        return scroll;
    }

    private void preferences() {
        LinearLayout panel = settingsPanel();
        CheckBox mirrored = check(panel, t("Modo zurdo", "Left-handed mode"), touch.mirrored);
        CheckBox monochrome = check(panel, t("Monocromo", "Monochrome"), touch.mono);
        CheckBox invert = check(panel, t("Invertir eje Y", "Invert Y axis"), touch.invertY);
        SeekBar opacity = slider(panel, t("Opacidad", "Opacity"), 65, Math.round(touch.opacity * 100) - 35);
        SeekBar sensitivity = slider(panel, t("Sensibilidad", "Sensitivity"), 175, Math.round(touch.sensitivity * 100) - 25);
        SeekBar deadZone = slider(panel, t("Zona muerta", "Dead zone"), 40, Math.round(touch.deadZone * 100));
        new AlertDialog.Builder(this).setTitle(t("Controles", "Controls")).setView(scroll(panel))
            .setNegativeButton(android.R.string.cancel, null)
            .setPositiveButton(android.R.string.ok, (dialog, which) -> {
                touch.mirrored = mirrored.isChecked();
                touch.mono = monochrome.isChecked();
                touch.invertY = invert.isChecked();
                touch.opacity = (35 + opacity.getProgress()) / 100f;
                touch.sensitivity = (25 + sensitivity.getProgress()) / 100f;
                touch.deadZone = deadZone.getProgress() / 100f;
                touch.saveSettings();
            }).show();
    }

    private void diagnostics() {
        String info = "Touch Lab 0.2.0\nAndroid " + Build.VERSION.RELEASE + " / API " + Build.VERSION.SDK_INT +
            "\nABI " + String.join(", ", Build.SUPPORTED_ABIS) + "\n" + t("Perfil ", "Profile ") + touch.context +
            "\n" + t("Entrada nativa JNI · Canvas Android", "Native JNI input · Android Canvas");
        new AlertDialog.Builder(this).setTitle(t("Diagnósticos", "Diagnostics")).setMessage(info)
            .setPositiveButton(android.R.string.ok, null).show();
    }

    private void selectDocument(boolean export) {
        Intent intent = new Intent(export ? Intent.ACTION_CREATE_DOCUMENT : Intent.ACTION_OPEN_DOCUMENT);
        intent.addCategory(Intent.CATEGORY_OPENABLE);
        intent.setType(export ? "application/json" : "*/*");
        if (export) intent.putExtra(Intent.EXTRA_TITLE, "touchlab-" + touch.context + ".json");
        try {
            startActivityForResult(intent, export ? EXPORT : IMPORT);
        } catch (ActivityNotFoundException error) {
            status.setText(t("Selector de archivos no disponible", "File picker unavailable"));
        }
    }

    @Override protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request, result, data);
        if (result != RESULT_OK || data == null || data.getData() == null || touch == null) return;
        try {
            if (request == EXPORT) {
                try (OutputStream stream = getContentResolver().openOutputStream(data.getData(), "wt")) {
                    if (stream == null) throw new IOException("No writable stream");
                    stream.write((touch.exportLayout().toString(2) + "\n").getBytes(StandardCharsets.UTF_8));
                }
                status.setText(t("Perfil exportado", "Profile exported"));
            } else if (request == IMPORT) {
                try (InputStream stream = getContentResolver().openInputStream(data.getData());
                     ByteArrayOutputStream buffer = new ByteArrayOutputStream()) {
                    if (stream == null) throw new IOException("No readable stream");
                    byte[] block = new byte[4096];
                    for (int count; (count = stream.read(block)) != -1;) {
                        if (buffer.size() + count > 65536) throw new IOException("Profile exceeds 64 KiB");
                        buffer.write(block, 0, count);
                    }
                    touch.importLayout(new JSONObject(buffer.toString(StandardCharsets.UTF_8.name())));
                }
                status.setText(t("Perfil importado", "Profile imported"));
            }
        } catch (IOException | JSONException error) {
            status.setText(t("Error de perfil", "Profile error") + " · " + error.getMessage());
        }
        touch.requestFocus();
    }

    @Override protected void onResume() {
        super.onResume();
        getSystemService(InputManager.class).registerInputDeviceListener(this, null);
    }

    @Override protected void onSaveInstanceState(Bundle state) {
        if (touch != null) state.putString("profile", touch.context);
        super.onSaveInstanceState(state);
    }

    @Override protected void onPause() {
        getSystemService(InputManager.class).unregisterInputDeviceListener(this);
        if (touch != null) touch.cancel();
        super.onPause();
    }

    @Override protected void onDestroy() {
        if (touch != null) touch.close();
        super.onDestroy();
    }

    @Override public void onInputDeviceAdded(int id) {}
    @Override public void onInputDeviceChanged(int id) { if (touch != null) touch.cancel(); }
    @Override public void onInputDeviceRemoved(int id) { if (touch != null) touch.cancel(); }

    private Button button(String label, Runnable action) {
        Button button = new Button(this);
        button.setText(label);
        button.setTextColor(TEXT);
        button.setTextSize(13);
        button.setAllCaps(false);
        button.setMinWidth(dp(42));
        button.setBackgroundTintList(ColorStateList.valueOf(0xff344439));
        button.setOnClickListener(view -> { action.run(); touch.requestFocus(); });
        return button;
    }

    private TextView text(String label, int size, int color) {
        TextView view = new TextView(this);
        view.setText(label);
        view.setTextColor(color);
        view.setTextSize(size);
        return view;
    }

    private CheckBox check(LinearLayout parent, String label, boolean value) {
        CheckBox checkbox = new CheckBox(this);
        checkbox.setText(label);
        checkbox.setChecked(value);
        parent.addView(checkbox);
        return checkbox;
    }

    private SeekBar slider(LinearLayout parent, String label, int max, int value) {
        parent.addView(text(label, 14, Color.WHITE));
        SeekBar bar = new SeekBar(this);
        bar.setMax(max);
        bar.setProgress(value);
        bar.setContentDescription(label);
        parent.addView(bar);
        return bar;
    }

    private String t(String es, String en) { return spanish ? es : en; }
    private int dp(float value) { return Math.round(value * getResources().getDisplayMetrics().density); }
}
