package org.touchlab.evolved;

import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.PorterDuff;
import android.graphics.PorterDuffColorFilter;
import android.graphics.RectF;
import android.os.SystemClock;
import android.util.Log;
import android.view.InputDevice;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.View;

import org.json.JSONException;
import org.json.JSONObject;

import java.io.IOException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

import static org.touchlab.evolved.ControlAdjustment.*;

final class TouchSurface extends View {
    interface Feedback { void show(String message); }

    private final Profiles profiles;
    private final SharedPreferences prefs;
    private final Feedback feedback;
    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG);
    private final Path octagon = new Path();
    private final RectF shape = new RectF(), safe = new RectF();
    private long input = NativeInput.create(), lastFrame;
    private List<Profiles.Control> slots = Collections.emptyList();
    private List<Profiles.Control> visible = Collections.emptyList();
    private float[] frame = new float[0];
    private float scale, actorX = .47f, actorY = .55f, cameraAngle, pulse;
    private float gamepadX, gamepadY, lastDragX, lastDragY;
    private int editorPointer = -1;
    private boolean hardwareProbe;
    private Profiles.Control selection;
    private ControlAdjustment dragStart;
    String context = "on_foot";
    boolean editing, mirrored, variant, mono, invertY;
    float opacity = .86f, sensitivity = 1, deadZone = .12f;

    TouchSurface(Context context, Profiles profiles, Feedback feedback, boolean selfTest) {
        super(context);
        this.profiles = profiles;
        this.feedback = feedback;
        prefs = context.getSharedPreferences(selfTest ? "touch_profiles_selftest" : "touch_profiles_v1", Context.MODE_PRIVATE);
        mirrored = prefs.getBoolean("mirrored", false);
        mono = prefs.getBoolean("mono", false);
        invertY = prefs.getBoolean("invert_y", false);
        opacity = prefs.getFloat("opacity", .86f);
        sensitivity = prefs.getFloat("sensitivity", 1);
        deadZone = prefs.getFloat("dead_zone", .12f);
        setFocusableInTouchMode(true);
        selectProfile(this.context);
    }

    void selectProfile(String name) {
        context = name;
        cancel();
        selection = null;
        try {
            slots = profiles.controls(name);
            try {
                setAdjustments(ProfileDocument.readStored(name, new JSONObject(prefs.getString("layout_" + name, "{}")), kinds()));
                if (!validGeometry()) setAdjustments(Collections.emptyMap());
            } catch (JSONException ignored) {
                setAdjustments(Collections.emptyMap());
            }
            rebuild();
        } catch (JSONException | IOException error) {
            slots = Collections.emptyList();
            rebuild();
            feedback.show(error.toString());
        }
    }

    void toggleEditor() {
        cancel();
        editing = !editing;
        selection = null;
        rebuild();
    }

    void saveSettings() {
        prefs.edit().putBoolean("mirrored", mirrored).putBoolean("mono", mono).putBoolean("invert_y", invertY)
            .putFloat("opacity", opacity).putFloat("sensitivity", sensitivity).putFloat("dead_zone", deadZone).apply();
        rebuild();
    }

    void resetLayout() {
        cancel();
        setAdjustments(Collections.emptyMap());
        prefs.edit().remove("layout_" + context).apply();
        rebuild();
    }

    private void setAdjustments(Map<String, ControlAdjustment> adjustments) {
        for (Profiles.Control slot : slots) {
            ControlAdjustment value = adjustments.get(slot.id);
            slot.adjustment = value == null ? DEFAULT : value;
        }
    }

    JSONObject exportLayout() throws JSONException {
        return ProfileDocument.encode(context, adjustments());
    }

    void importLayout(JSONObject document) throws JSONException {
        Map<String, ControlAdjustment> proposed = ProfileDocument.read(context, document, kinds());
        cancel();
        Map<String, ControlAdjustment> old = adjustments();
        try {
            setAdjustments(proposed);
            if (!validGeometry()) throw new JSONException("Controls overlap or exceed the safe area");
            saveLayout();
            rebuild();
        } catch (JSONException error) {
            setAdjustments(old);
            layoutSlots();
            throw error;
        }
    }

    private Map<String, ControlAdjustment> adjustments() {
        Map<String, ControlAdjustment> values = new LinkedHashMap<>();
        for (Profiles.Control slot : slots) values.put(slot.id, slot.adjustment);
        return values;
    }

    private Map<String, Integer> kinds() {
        Map<String, Integer> values = new LinkedHashMap<>();
        for (Profiles.Control slot : slots) values.put(slot.id, slot.kind);
        return values;
    }

    private void saveLayout() throws JSONException {
        String document = exportLayout().toString();
        prefs.edit().putString("layout_" + context, document).apply();
    }

    Profiles.Control selectedControl() { return selection; }

    void updateControl(Profiles.Control target, ControlAdjustment value) throws JSONException {
        if (target == null || target != selection) throw new JSONException("Select a control first");
        cancel();
        ControlAdjustment previous = target.adjustment;
        target.adjustment = value;
        try {
            if (!validGeometry()) throw new JSONException("Controls overlap or exceed the safe area");
            saveLayout();
        } catch (JSONException error) {
            target.adjustment = previous;
            layoutSlots();
            invalidate();
            throw error;
        }
        rebuild();
    }

    boolean resize(float multiplier) {
        if (selection == null) return false;
        ControlAdjustment current = selection.adjustment;
        float size = Math.max(MIN_SCALE, Math.min(MAX_SCALE, current.scale * multiplier));
        if (size == current.scale) return false;
        try {
            updateControl(selection, current.geometry(current.x, current.y, size));
            return true;
        } catch (JSONException error) {
            feedback.show(error.getMessage());
            return false;
        }
    }

    private void persistEditorChange() {
        try { saveLayout(); } catch (JSONException error) { feedback.show(error.getMessage()); }
    }

    private void layoutSlots() {
        for (Profiles.Control slot : slots) slot.place(safe, scale, mirrored);
    }

    private boolean validGeometry() {
        List<LayoutBounds.Region> boxes = new ArrayList<>(slots.size());
        for (Profiles.Control slot : slots) boxes.add(slot.geometry.reference(slot.adjustment));
        layoutSlots();
        return LayoutBounds.fits(boxes);
    }

    private void rebuild() {
        cancel();
        List<Profiles.Control> enabled = new ArrayList<>();
        Set<String> capabilities = profiles.defaultCapabilities(context, variant);
        for (Profiles.Control slot : slots) {
            if (editing || (!slot.adjustment.hidden && (slot.capability.isEmpty() || capabilities.contains(slot.capability)))) {
                enabled.add(slot);
            }
        }
        visible = enabled;
        frame = new float[enabled.size() * 4];
        updateNativeLayout();
        invalidate();
    }

    @Override protected void onSizeChanged(int w, int h, int previousW, int previousH) {
        float margin = Math.min(w, h) * .025f;
        safe.set(margin, margin, w - margin, h - margin);
        scale = Math.min(safe.height() / LayoutBounds.HEIGHT, safe.width() / LayoutBounds.WIDTH);
        updateNativeLayout();
    }

    private void updateNativeLayout() {
        if (input == 0) return;
        cancel();
        layoutSlots();
        float[] description = new float[visible.size() * 9];
        for (int i = 0; i < visible.size(); i++) {
            Profiles.Control slot = visible.get(i);
            ControlAdjustment adjustment = slot.adjustment;
            int j = i * 9;
            description[j] = slot.centerX;
            description[j + 1] = slot.centerY;
            description[j + 2] = slot.hit.width();
            description[j + 3] = slot.hit.height();
            description[j + 4] = adjustment.inputKind(slot.kind);
            description[j + 5] = adjustment.sensitivity == null ? sensitivity : adjustment.sensitivity;
            description[j + 6] = adjustment.deadZone == null ? deadZone : adjustment.deadZone;
            description[j + 7] = Boolean.TRUE.equals(adjustment.invertX) ? 1 : 0;
            description[j + 8] = (adjustment.invertY == null ? invertY : adjustment.invertY) ? 1 : 0;
        }
        NativeInput.configure(input, description, profiles.repeatDelay, profiles.repeatInterval);
    }

    void cancel() {
        if (input != 0) NativeInput.cancel(input);
        cancelDrag();
        gamepadX = gamepadY = 0;
        invalidate();
    }

    private void cancelDrag() {
        if (dragStart != null && selection != null) {
            selection.adjustment = dragStart;
            layoutSlots();
        }
        dragStart = null;
        editorPointer = -1;
    }

    void close() {
        if (input != 0) NativeInput.destroy(input);
        input = 0;
    }

    @Override public void onWindowFocusChanged(boolean focused) {
        super.onWindowFocusChanged(focused);
        if (!focused) cancel();
    }

    @Override public boolean onTouchEvent(MotionEvent event) {
        int i = event.getActionIndex();
        int action = event.getActionMasked();
        int pointer = event.getPointerId(i);
        if (editing) {
            editGesture(event, action, pointer, i);
        } else if (input != 0) {
            switch (action) {
                case MotionEvent.ACTION_DOWN: case MotionEvent.ACTION_POINTER_DOWN:
                    NativeInput.down(input, pointer, event.getX(i), event.getY(i), event.getEventTime());
                    break;
                case MotionEvent.ACTION_MOVE:
                    for (int p = 0; p < event.getPointerCount(); p++) {
                        NativeInput.move(input, event.getPointerId(p), event.getX(p), event.getY(p));
                    }
                    break;
                case MotionEvent.ACTION_UP: case MotionEvent.ACTION_POINTER_UP:
                    boolean canceled = (event.getFlags() & MotionEvent.FLAG_CANCELED) != 0;
                    if (!canceled) NativeInput.move(input, pointer, event.getX(i), event.getY(i));
                    NativeInput.up(input, pointer, canceled);
                    if (!canceled && action == MotionEvent.ACTION_UP) performClick();
                    break;
                case MotionEvent.ACTION_CANCEL: cancel(); break;
                default: break;
            }
        }
        invalidate();
        return true;
    }

    @Override public boolean performClick() { super.performClick(); return true; }

    void testAndroidEvents() {
        selectProfile("on_foot");
        resetLayout();
        int movement = index("move_stick"), jumping = index("jump");
        Profiles.Control stick = visible.get(movement), jump = visible.get(jumping);
        long time = SystemClock.uptimeMillis();
        send(time, MotionEvent.ACTION_DOWN, new int[]{17}, stick.centerX, stick.centerY);
        send(time, MotionEvent.ACTION_POINTER_DOWN | 1 << MotionEvent.ACTION_POINTER_INDEX_SHIFT, new int[]{17, 2},
             stick.centerX, stick.centerY, jump.centerX, jump.centerY);
        send(time, MotionEvent.ACTION_MOVE, new int[]{17, 2},
             stick.centerX + stick.radius / 2, stick.centerY, jump.centerX, jump.centerY);
        NativeInput.read(input, frame, time);
        require(frame[movement * 4] > 0 && frame[movement * 4 + 2] == 1, "motion routed by pointer ID");
        require(frame[jumping * 4 + 2] == 1 && frame[jumping * 4 + 3] == 1, "simultaneous jump pulse");
        send(time, MotionEvent.ACTION_POINTER_UP, new int[]{17, 2},
             stick.centerX + stick.radius / 2, stick.centerY, jump.centerX, jump.centerY);
        NativeInput.read(input, frame, time);
        require(frame[movement * 4] == 0 && frame[jumping * 4 + 2] == 1, "independent release");
        send(time, MotionEvent.ACTION_CANCEL, new int[]{2}, jump.centerX, jump.centerY);
        NativeInput.read(input, frame, time);
        require(frame[jumping * 4 + 2] == 0, "cancel releases remaining pointer");
        toggleEditor();
        send(time, MotionEvent.ACTION_DOWN, new int[]{5}, jump.centerX, jump.centerY);
        NativeInput.read(input, frame, time);
        require(frame[index("jump") * 4 + 3] == 0, "editor suppresses gameplay actions");
        toggleEditor();
        testRejectedEdit();
        testEditorRoundTrip(time);
        selectProfile("car");
        require(index("nitro") == -1, "unavailable capability hidden");
        variant = true;
        selectProfile("car");
        require(index("nitro") >= 0, "available capability shown");
        variant = false;
        selectProfile("on_foot");
        Profiles.Control target = visible.get(index("jump"));
        int[] screen = new int[2];
        getLocationOnScreen(screen);
        hardwareProbe = true;
        Log.i("TouchLab", "ADB_TAP_TARGET " + Math.round(screen[0] + target.centerX) + " " +
            Math.round(screen[1] + target.centerY));
    }

    private void testRejectedEdit() {
        float original = visible.get(index("jump")).centerX;
        try {
            JSONObject invalid = new JSONObject().put("version", 1).put("profile", context).put("controls",
                new JSONObject().put("jump", new JSONObject().put("x", -77).put("y", 0).put("scale", 1)));
            importLayout(invalid);
            throw new AssertionError("editor accepted overlapping controls");
        } catch (JSONException expected) {
            require(visible.get(index("jump")).centerX == original, "rejected edit preserves previous geometry");
        }
    }

    private void testEditorRoundTrip(long time) {
        try {
            toggleEditor();
            Profiles.Control map = visible.get(index("map"));
            float originalY = map.centerY;
            send(time, MotionEvent.ACTION_DOWN, new int[]{5}, map.centerX, map.centerY);
            send(time, MotionEvent.ACTION_MOVE, new int[]{5}, map.centerX, originalY + 15 * scale);
            require(map.centerY > originalY, "drag updates selected control");
            send(time, MotionEvent.ACTION_CANCEL, new int[]{5}, map.centerX, map.centerY);
            require(map.centerY == originalY, "cancelled drag rolls back");
            updateControl(map, ControlAdjustment.parse(new JSONObject().put("hidden", true)
                .put("tint", "#83AC5F").put("opacity", 65), map.kind, ProfileDocument.VERSION));
            JSONObject exported = exportLayout();
            toggleEditor();
            require(index("map") < 0, "hidden control is excluded from input");
            selectProfile("car");
            require(exportLayout().getJSONObject("controls").isNull("map"), "other profiles remain independent");
            selectProfile("on_foot");
            require(index("map") < 0, "hidden control persists when reloading the profile");
            resetLayout();
            require(index("map") >= 0, "restoring the profile makes the control visible");
            importLayout(exported);
            toggleEditor();
            map = visible.get(index("map"));
            require(map.adjustment.hidden && map.adjustment.opacity == 65 && "#83AC5F".equals(map.adjustment.tint),
                "hidden control and style survive JSON export and import");
            toggleEditor();
        } catch (JSONException error) {
            throw new AssertionError("Editor round trip", error);
        } finally {
            resetLayout();
        }
    }

    private int index(String action) {
        for (int i = 0; i < visible.size(); i++) if (visible.get(i).id.equals(action)) return i;
        return -1;
    }

    private void send(long time, int action, int[] ids, float... position) {
        MotionEvent.PointerProperties[] props = new MotionEvent.PointerProperties[ids.length];
        MotionEvent.PointerCoords[] coords = new MotionEvent.PointerCoords[ids.length];
        for (int i = 0; i < ids.length; i++) {
            props[i] = new MotionEvent.PointerProperties();
            props[i].id = ids[i];
            props[i].toolType = MotionEvent.TOOL_TYPE_FINGER;
            coords[i] = new MotionEvent.PointerCoords();
            coords[i].x = position[i * 2];
            coords[i].y = position[i * 2 + 1];
            coords[i].pressure = coords[i].size = 1;
        }
        MotionEvent event = MotionEvent.obtain(time, time, action, ids.length, props, coords,
            0, 0, 1, 1, 0, 0, InputDevice.SOURCE_TOUCHSCREEN, 0);
        try { onTouchEvent(event); } finally { event.recycle(); }
    }

    private static void require(boolean condition, String feature) {
        if (!condition) throw new AssertionError(feature);
    }

    private void editGesture(MotionEvent event, int action, int pointer, int index) {
        if (action == MotionEvent.ACTION_DOWN) {
            cancelDrag();
            lastDragX = event.getX(index);
            lastDragY = event.getY(index);
            selection = null;
            for (Profiles.Control slot : visible) {
                if (slot.hit.contains(lastDragX, lastDragY)) {
                    selection = slot;
                    dragStart = slot.adjustment;
                    feedback.show(slot.label);
                    editorPointer = pointer;
                    break;
                }
            }
        } else if (action == MotionEvent.ACTION_MOVE && selection != null && editorPointer >= 0 && scale > 0) {
            int p = event.findPointerIndex(editorPointer);
            if (p < 0) return;
            float x = event.getX(p), y = event.getY(p);
            ControlAdjustment old = selection.adjustment;
            float dx = Math.max(-MAX_X, Math.min(MAX_X, old.x + (x - lastDragX) / scale * (mirrored ? -1 : 1)));
            float dy = Math.max(-MAX_Y, Math.min(MAX_Y, old.y + (y - lastDragY) / scale));
            selection.adjustment = old.geometry(dx, dy, old.scale);
            lastDragX = x;
            lastDragY = y;
            if (!validGeometry()) {
                selection.adjustment = old;
                layoutSlots();
            }
        } else if (action == MotionEvent.ACTION_CANCEL) {
            cancelDrag();
        } else if ((action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_POINTER_UP) && pointer == editorPointer) {
            if ((event.getFlags() & MotionEvent.FLAG_CANCELED) != 0) {
                cancelDrag();
            } else {
                editorPointer = -1;
                dragStart = null;
                persistEditorChange();
            }
        }
    }

    @Override public boolean onGenericMotionEvent(MotionEvent event) {
        if (!editing && (event.getSource() & InputDevice.SOURCE_JOYSTICK) == InputDevice.SOURCE_JOYSTICK &&
            event.getAction() == MotionEvent.ACTION_MOVE) {
            gamepadX = padAxis(event, MotionEvent.AXIS_X);
            gamepadY = padAxis(event, MotionEvent.AXIS_Y);
            invalidate();
            return true;
        }
        return super.onGenericMotionEvent(event);
    }

    private float padAxis(MotionEvent event, int axis) {
        float value = event.getAxisValue(axis);
        InputDevice device = event.getDevice();
        InputDevice.MotionRange range = device == null ? null : device.getMotionRange(axis, event.getSource());
        return Math.abs(value) <= Math.max(deadZone, range == null ? 0 : range.getFlat()) ? 0 : value;
    }

    @Override public boolean onKeyDown(int keyCode, KeyEvent event) {
        if (!editing && (event.getSource() & InputDevice.SOURCE_GAMEPAD) == InputDevice.SOURCE_GAMEPAD &&
            keyCode == KeyEvent.KEYCODE_BUTTON_A) {
            pulse = 1;
            feedback.show("A · Gamepad");
            invalidate();
            return true;
        }
        return super.onKeyDown(keyCode, event);
    }

    @Override protected void onDraw(Canvas canvas) {
        super.onDraw(canvas);
        long now = SystemClock.uptimeMillis();
        float dt = lastFrame == 0 ? 0 : Math.min(50, now - lastFrame) / 1000f;
        lastFrame = now;
        if (!editing && input != 0) NativeInput.read(input, frame, now);
        boolean active = !editing && updateScene(dt);
        drawScene(canvas);
        for (int i = 0; i < visible.size(); i++) drawControl(canvas, visible.get(i), i * 4);
        if (active) postInvalidateOnAnimation();
    }

    private boolean updateScene(float dt) {
        float horizontal = gamepadX, vertical = gamepadY;
        boolean active = gamepadX != 0 || gamepadY != 0;
        for (int i = 0; i < visible.size(); i++) {
            Profiles.Control slot = visible.get(i);
            int j = i * 4;
            float x = frame[j], y = frame[j + 1];
            if (slot.kind == CAMERA) cameraAngle += x * 30;
            if (slot.kind >= FIXED && slot.kind <= SLIDER) {
                horizontal += x;
                vertical += y;
            }
            if (frame[j + 2] != 0) {
                active = true;
                if (slot.id.equals("accelerate") || slot.id.equals("pedal") || slot.id.equals("ascend")) vertical -= .6f;
                if (slot.id.equals("brake") || slot.id.equals("descend")) vertical += .35f;
            }
            if (frame[j + 3] > 0) {
                pulse = 1;
                feedback.show(slot.label + " · " + (int) frame[j + 3]);
                if (hardwareProbe && slot.id.equals("jump")) {
                    hardwareProbe = false;
                    Log.i("TouchLab", "ADB_TAP_PASS");
                }
            }
        }
        actorX = Math.max(.28f, Math.min(.64f, actorX + horizontal * dt * .32f));
        actorY = Math.max(.18f, Math.min(.84f, actorY + vertical * dt * .52f));
        pulse = Math.max(0, pulse - dt * 1.9f);
        return active || pulse > 0;
    }

    private void drawScene(Canvas canvas) {
        canvas.drawColor(0xff141b18);
        paint.setColor(0xff25362d);
        paint.setStrokeWidth(1.2f);
        final float center = getWidth() * .5f;
        for (int i = 0; i < 17; i++) {
            float y = getHeight() * (.28f + .72f * i * i / 256f);
            canvas.drawLine(0, y, getWidth(), y, paint);
            canvas.drawLine(center, getHeight() * .28f, (i - 4) * getWidth() / 9f, getHeight(), paint);
        }
        float x = actorX * getWidth(), y = actorY * getHeight(), r = 27 * scale;
        paint.setColor(0xff283e2f);
        canvas.drawCircle(x, y, r * (1.45f + pulse), paint);
        canvas.save();
        canvas.rotate(cameraAngle, x, y);
        Path tip = octagon;
        tip.rewind();
        tip.moveTo(x, y - r);
        tip.lineTo(x + r * .77f, y + r * .67f);
        tip.lineTo(x, y + r * .36f);
        tip.lineTo(x - r * .77f, y + r * .67f);
        tip.close();
        paint.setColor(0xffcadcaa);
        canvas.drawPath(tip, paint);
        canvas.restore();
    }

    private void drawControl(Canvas canvas, Profiles.Control slot, int value) {
        boolean held = !editing && frame[value + 2] > 0;
        Profiles.Theme theme = mono ? profiles.monochrome : profiles.olive;
        ControlAdjustment adjustment = slot.adjustment;
        int accent = adjustment.tint == null ? theme.accent : adjustment.tintColor;
        int edge = adjustment.tint == null ? theme.edge : accent;
        int strokeAlpha = selection == slot || held ? 255 : 170;
        float visibility = adjustment.hidden ? .34f : 1;
        if (slot.kind == CAMERA) {
            if (!editing && !held) return;
            paint.setColor(selection == slot || held ? accent : edge);
            paint.setAlpha(Math.round(strokeAlpha * visibility * adjustment.opacity / 100));
            paint.setStyle(Paint.Style.STROKE);
            paint.setStrokeWidth(1.5f);
            canvas.drawRoundRect(slot.hit, 14 * scale, 14 * scale, paint);
            paint.setStyle(Paint.Style.FILL);
            return;
        }
        float x = slot.centerX, y = slot.centerY, r = slot.radius;
        shape.set(x - r, y - r, x + r, y + r);
        paint.setColor(held ? accent : theme.shell);
        paint.setAlpha(Math.round((held ? 235 : opacity * 255) * visibility * adjustment.opacity / 100));
        drawShape(canvas, slot, x, y, r);
        paint.setColor(selection == slot || held ? accent : edge);
        paint.setAlpha(Math.round(strokeAlpha * visibility));
        paint.setStrokeWidth(Math.max(1, (selection == slot ? 2.4f : 1.2f) * scale));
        paint.setStyle(Paint.Style.STROKE);
        drawShape(canvas, slot, x, y, r);
        paint.setStyle(Paint.Style.FILL);
        paint.setColor(Color.WHITE);
        paint.setAlpha(Math.round(visibility * 255));
        int activeGlyph = Color.luminance(accent) >= .18f ? Color.BLACK : Color.WHITE;
        paint.setColorFilter(new PorterDuffColorFilter(held ? activeGlyph : theme.glyph, PorterDuff.Mode.SRC_IN));
        canvas.drawBitmap(slot.icon.image, null, shape, paint);
        paint.setColorFilter(null);
        if (held && slot.kind >= FIXED && slot.kind <= SLIDER) {
            paint.setColor(activeGlyph);
            canvas.drawCircle(x + frame[value] * r * .62f, y + frame[value + 1] * r * .62f, r * .14f, paint);
        }
    }

    private void drawShape(Canvas canvas, Profiles.Control slot, float x, float y, float r) {
        if (!slot.icon.octagon) {
            canvas.drawCircle(x, y, r, paint);
            return;
        }
        float cut = r * .49f;
        octagon.rewind();
        octagon.moveTo(x - cut, y - r);
        octagon.lineTo(x + cut, y - r);
        octagon.lineTo(x + r, y - cut);
        octagon.lineTo(x + r, y + cut);
        octagon.lineTo(x + cut, y + r);
        octagon.lineTo(x - cut, y + r);
        octagon.lineTo(x - r, y + cut);
        octagon.lineTo(x - r, y - cut);
        octagon.close();
        canvas.drawPath(octagon, paint);
    }
}
