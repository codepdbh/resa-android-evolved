package org.touchlab.evolved;

import org.json.JSONException;
import org.json.JSONObject;

import java.util.Iterator;
import java.util.Locale;

final class ControlAdjustment {
    static final int PRESS = 0, HOLD = 1, RELEASE = 2, REPEAT = 3;
    static final int FIXED = 4, DYNAMIC = 5, DPAD = 6, SLIDER = 7, CAMERA = 8;
    static final float MAX_X = 115, MAX_Y = 160, MIN_SCALE = .65f, MAX_SCALE = 1.5f;
    static final ControlAdjustment DEFAULT = new ControlAdjustment(0, 0, 1, false, 100, null,
        null, null, null, null, null);

    final float x, y, scale;
    final boolean hidden;
    final int opacity;
    final String tint, stick;
    final int tintColor;
    final Float sensitivity, deadZone;
    final Boolean invertX, invertY;

    private ControlAdjustment(float x, float y, float scale, boolean hidden, int opacity, String tint,
        Float sensitivity, Float deadZone, Boolean invertX, Boolean invertY, String stick) {
        this.x = x;
        this.y = y;
        this.scale = scale;
        this.hidden = hidden;
        this.opacity = opacity;
        this.tint = tint;
        this.tintColor = tint == null ? 0 : 0xff000000 | Integer.parseInt(tint.substring(1), 16);
        this.sensitivity = sensitivity;
        this.deadZone = deadZone;
        this.invertX = invertX;
        this.invertY = invertY;
        this.stick = stick;
    }

    ControlAdjustment geometry(float x, float y, float scale) {
        return new ControlAdjustment(x, y, scale, hidden, opacity, tint, sensitivity, deadZone, invertX, invertY, stick);
    }

    int inputKind(int base) {
        if (stick == null) return base;
        return stick.equals("dynamic") ? DYNAMIC : FIXED;
    }

    static boolean canChangeStick(int kind) { return kind == FIXED || kind == DYNAMIC; }
    static boolean canChangeGain(int kind) { return canChangeStick(kind) || kind == CAMERA; }
    static boolean canChangeDeadZone(int kind) { return canChangeStick(kind) || kind == DPAD; }
    static boolean canInvertX(int kind) { return kind >= FIXED; }
    static boolean canInvertY(int kind) { return canInvertX(kind) && kind != SLIDER; }

    static ControlAdjustment parse(JSONObject value, int kind, int version) throws JSONException {
        Float x = number(value, "x", -MAX_X, MAX_X);
        Float y = number(value, "y", -MAX_Y, MAX_Y);
        Float scale = number(value, "scale", MIN_SCALE, MAX_SCALE);
        Boolean hidden = flag(value, "hidden");
        Float opacity = number(value, "opacity", 20, 100);
        if (opacity != null && opacity != opacity.intValue()) throw new JSONException("opacity must be an integer");
        String tint = string(value, "tint");
        if (tint != null && !tint.matches("#[0-9A-Fa-f]{6}")) throw new JSONException("tint must be #RRGGBB");
        Float gain = number(value, "sensitivity", .25f, 2);
        Float deadZone = number(value, "dead_zone", 0, .4f);
        Boolean invertX = flag(value, "invert_x");
        Boolean invertY = flag(value, "invert_y");
        String stick = string(value, "stick");
        if (stick != null && !stick.equals("fixed") && !stick.equals("dynamic")) {
            throw new JSONException("stick must be fixed or dynamic");
        }
        if ((gain != null && !canChangeGain(kind)) || (deadZone != null && !canChangeDeadZone(kind)) ||
            (invertX != null && !canInvertX(kind)) || (invertY != null && !canInvertY(kind)) ||
            (stick != null && !canChangeStick(kind))) {
            throw new JSONException("Axis setting is incompatible with this control");
        }
        for (Iterator<String> keys = value.keys(); keys.hasNext();) {
            String key = keys.next();
            switch (key) {
                case "x": case "y": case "scale": break;
                case "hidden": case "opacity": case "tint": case "sensitivity": case "dead_zone":
                case "invert_x": case "invert_y": case "stick":
                    if (version < 2) throw new JSONException("Version 2 required for " + key);
                    break;
                default: throw new JSONException("Unknown setting: " + key);
            }
        }
        return new ControlAdjustment(x == null ? 0 : x, y == null ? 0 : y, scale == null ? 1 : scale,
            Boolean.TRUE.equals(hidden), opacity == null ? 100 : opacity.intValue(),
            tint == null ? null : tint.toUpperCase(Locale.ROOT), gain, deadZone, invertX, invertY, stick);
    }

    JSONObject json() throws JSONException {
        JSONObject value = new JSONObject();
        if (x != 0) value.put("x", x);
        if (y != 0) value.put("y", y);
        if (scale != 1) value.put("scale", scale);
        if (hidden) value.put("hidden", true);
        if (opacity != 100) value.put("opacity", opacity);
        if (tint != null) value.put("tint", tint);
        if (sensitivity != null) value.put("sensitivity", sensitivity);
        if (deadZone != null) value.put("dead_zone", deadZone);
        if (invertX != null) value.put("invert_x", invertX);
        if (invertY != null) value.put("invert_y", invertY);
        if (stick != null) value.put("stick", stick);
        return value;
    }

    private static Float number(JSONObject value, String key, float min, float max) throws JSONException {
        if (!value.has(key)) return null;
        Object data = value.get(key);
        if (!(data instanceof Number)) throw new JSONException(key + " must be a number");
        double number = ((Number) data).doubleValue();
        if (!Double.isFinite(number) || number < min - 1e-8 || number > max + 1e-8) {
            throw new JSONException(key + " is outside its supported range");
        }
        return (float) number;
    }

    private static Boolean flag(JSONObject value, String key) throws JSONException {
        if (!value.has(key)) return null;
        Object data = value.get(key);
        if (!(data instanceof Boolean)) throw new JSONException(key + " must be a boolean");
        return (Boolean) data;
    }

    private static String string(JSONObject value, String key) throws JSONException {
        if (!value.has(key)) return null;
        Object data = value.get(key);
        if (!(data instanceof String)) throw new JSONException(key + " must be a string");
        return (String) data;
    }
}
