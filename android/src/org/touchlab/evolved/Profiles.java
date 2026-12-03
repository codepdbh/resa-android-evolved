package org.touchlab.evolved;

import android.content.res.AssetManager;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Color;
import android.graphics.RectF;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

import static org.touchlab.evolved.ControlAdjustment.*;

final class Profiles {
    static final class Icon {
        final Bitmap image;
        final boolean octagon;

        Icon(Bitmap image, boolean octagon) {
            this.image = image;
            this.octagon = octagon;
        }
    }

    static final class Control {
        final String id, label, capability;
        final Icon icon;
        final int kind;
        final LayoutBounds.Region geometry;
        final float size;
        final RectF hit = new RectF();
        float centerX, centerY, radius;
        ControlAdjustment adjustment = DEFAULT;

        Control(JSONObject slot, JSONObject action, Icon icon) throws JSONException {
            this.icon = icon;
            id = action.getString("id");
            label = action.getString("label");
            capability = slot.optString("capability");
            boolean right = slot.getString("anchor").equals("right");
            float x = (float) slot.getDouble("x");
            float y = (float) slot.getDouble("y");
            size = (float) slot.getDouble("size");
            float extent = (float) slot.getDouble("hit");
            float width = (float) slot.optDouble("width", extent);
            float height = (float) slot.optDouble("height", extent);
            geometry = new LayoutBounds.Region(right, x, y, width, height);
            switch (slot.getString("widget")) {
                case "stick": kind = FIXED; break;
                case "dynamic_stick": kind = DYNAMIC; break;
                case "dpad": kind = DPAD; break;
                case "slider": kind = SLIDER; break;
                case "camera": kind = CAMERA; break;
                case "button":
                    switch (action.getString("behavior")) {
                        case "press": kind = PRESS; break;
                        case "hold": kind = HOLD; break;
                        case "release": kind = RELEASE; break;
                        case "repeat": kind = REPEAT; break;
                        default: throw new JSONException("Unknown button behavior: " + id);
                    }
                    break;
                default: throw new JSONException("Unknown widget: " + id);
            }
        }

        void place(RectF safe, float scale, boolean mirrored) {
            float relativeX = LayoutBounds.centerX(safe.width(), geometry.right, geometry.x * scale, adjustment.x * scale);
            centerX = mirrored ? safe.right - relativeX : safe.left + relativeX;
            centerY = safe.top + (geometry.y + adjustment.y) * scale;
            radius = size * scale * adjustment.scale / 2;
            float halfWidth = geometry.width * scale * adjustment.scale / 2;
            float halfHeight = geometry.height * scale * adjustment.scale / 2;
            hit.set(centerX - halfWidth, centerY - halfHeight, centerX + halfWidth, centerY + halfHeight);
        }
    }

    static final class Theme {
        final int glyph, shell, edge, accent;

        Theme(JSONObject colors) throws JSONException {
            glyph = Color.parseColor(colors.getString("glyph"));
            shell = Color.parseColor(colors.getString("shell"));
            edge = Color.parseColor(colors.getString("edge"));
            accent = Color.parseColor(colors.getString("accent"));
        }
    }

    final AssetManager assets;
    final List<String> ids = new ArrayList<>(), labels = new ArrayList<>();
    final Map<String, JSONObject> layouts = new HashMap<>(), actions = new HashMap<>();
    final Map<String, Icon> images = new HashMap<>();
    final JSONObject icons;
    final Theme olive, monochrome;
    final int repeatDelay, repeatInterval;

    Profiles(AssetManager assets) throws IOException, JSONException {
        this.assets = assets;
        JSONObject manifest = json("controls/controls_manifest.json");
        icons = manifest.getJSONObject("icons");
        JSONArray controls = manifest.getJSONArray("controls");
        for (int i = 0; i < controls.length(); i++) {
            JSONObject action = controls.getJSONObject(i);
            actions.put(action.getString("id"), action);
        }
        JSONArray contexts = manifest.getJSONArray("contexts");
        for (int i = 0; i < contexts.length(); i++) {
            String id = contexts.getString(i);
            JSONObject layout = json("controls/layouts/" + id + ".json");
            ids.add(id);
            labels.add(layout.getString("label"));
            layouts.put(id, layout);
        }
        olive = new Theme(json("controls/themes/olive.json"));
        monochrome = new Theme(json("controls/themes/monochrome.json"));
        repeatDelay = manifest.getJSONObject("repeat").getInt("delay_ms");
        repeatInterval = manifest.getJSONObject("repeat").getInt("interval_ms");
    }

    List<Control> controls(String name) throws IOException, JSONException {
        JSONArray entries = layouts.get(name).getJSONArray("controls");
        List<Control> result = new ArrayList<>();
        for (int i = 0; i < entries.length(); i++) {
            JSONObject slot = entries.getJSONObject(i);
            JSONObject action = actions.get(slot.getString("action"));
            result.add(new Control(slot, action, icon(action.getString("icon"))));
        }
        return result;
    }

    private Set<String> flags(String... values) { return new HashSet<>(Arrays.asList(values)); }

    Set<String> defaultCapabilities(String context, boolean variant) {
        switch (context) {
            case "on_foot": return variant ? flags("near_vehicle", "obstacle", "team", "dialogue") : flags("interaction");
            case "combat": return variant ? flags("unarmed", "alternate") : flags("ranged", "reloadable", "lock_on");
            case "plane": return variant ? flags("air_brakes", "retractable_gear") : flags();
            case "plane_vtol": case "helicopter":
                return variant ? flags("primary_tool", "secondary_tool", "lock_on", "mechanism") : flags();
            case "car": return variant ? flags("boost", "suspension", "radio", "activity") : flags("radio");
            case "motorcycle": return variant ? flags("shortcuts", "radio") : flags("radio");
            case "car_buttons": case "boat": return variant ? flags("reverse") : flags();
            case "train": return variant ? flags("reverse", "activity", "horn") : flags("horn");
            case "swimming": return variant ? flags("ledge") : flags();
            case "jetpack": return variant ? flags("ranged") : flags();
            case "special_vehicle": return variant ? flags("rotation", "extension", "load") : flags();
            case "minigames": return variant ? flags("exercise") : flags("timing", "rhythm");
            case "precision_activity": return variant ? flags("ball") : flags("cue");
            case "menu": return flags("overlay_visible", "map_available");
            case "cutscenes": return variant ? flags("skippable") : flags();
            default: return variant ? flags("mechanism", "activity") : flags();
        }
    }

    private Icon icon(String id) throws IOException, JSONException {
        Icon current = images.get(id);
        if (current != null) return current;
        JSONObject spec = icons.getJSONObject(id);
        try (InputStream stream = assets.open(spec.getJSONObject("png").getString("256"))) {
            Bitmap bitmap = BitmapFactory.decodeStream(stream);
            if (bitmap == null) throw new IOException("Invalid icon: " + id);
            current = new Icon(bitmap, spec.getString("shape").equals("octagon"));
            images.put(id, current);
        }
        return current;
    }

    private JSONObject json(String file) throws IOException, JSONException {
        try (InputStream input = assets.open(file); ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[4096];
            for (int count; (count = input.read(buffer)) >= 0;) output.write(buffer, 0, count);
            return new JSONObject(output.toString(StandardCharsets.UTF_8.name()));
        }
    }
}
