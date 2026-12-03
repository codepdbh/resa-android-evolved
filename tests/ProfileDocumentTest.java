package org.touchlab.evolved;

import org.json.JSONException;
import org.json.JSONObject;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.stream.Stream;

public final class ProfileDocumentTest {
    private static final Map<String, Integer> KINDS = new LinkedHashMap<>();

    static {
        KINDS.put("move_stick", ControlAdjustment.DYNAMIC);
        KINDS.put("jump", ControlAdjustment.PRESS);
        KINDS.put("camera_stick", ControlAdjustment.CAMERA);
        KINDS.put("power", ControlAdjustment.SLIDER);
        KINDS.put("dpad", ControlAdjustment.DPAD);
    }

    public static void main(String[] args) throws IOException, JSONException {
        legacyMigration();
        roundTrip();
        validation();
        geometry();
        builtInLayouts(Paths.get(args[0]));
        System.out.println("Profile migration, JSON round trip, validation and hitbox tests passed");
    }

    private static void legacyMigration() throws JSONException {
        JSONObject old = new JSONObject("{\"jump\":{\"x\":10,\"y\":-12,\"scale\":0.85}}");
        Map<String, ControlAdjustment> stored = ProfileDocument.readStored("on_foot", old, KINDS);
        JSONObject file = document(1, "on_foot", old);
        Map<String, ControlAdjustment> imported = ProfileDocument.read("on_foot", file, KINDS);
        for (ControlAdjustment adjustment : new ControlAdjustment[]{stored.get("jump"), imported.get("jump")}) {
            require(adjustment.x == 10 && adjustment.y == -12 && adjustment.scale == .85f, "legacy geometry retained");
            require(!adjustment.hidden && adjustment.opacity == 100 && adjustment.tint == null, "style starts at defaults");
        }
        JSONObject updated = ProfileDocument.encode("on_foot", stored);
        require(updated.getInt("version") == 2, "old preferences export as version 2");
        require(ProfileDocument.readStored("on_foot", updated, KINDS).get("jump").scale == .85f,
            "migrated preferences remain readable");
    }

    private static void roundTrip() throws JSONException {
        JSONObject movement = new JSONObject().put("x", 115).put("y", -160).put("scale", .65)
            .put("sensitivity", 1.75).put("dead_zone", .4).put("invert_x", true).put("invert_y", false)
            .put("stick", "fixed");
        JSONObject jump = new JSONObject().put("tint", "#83ac5f").put("opacity", 64).put("hidden", true);
        Map<String, ControlAdjustment> profile = ProfileDocument.read("on_foot", document(2, "on_foot",
            new JSONObject().put("move_stick", movement).put("jump", jump)), KINDS);
        profile.put("camera_stick", ControlAdjustment.DEFAULT);
        JSONObject exported = ProfileDocument.encode("on_foot", profile);
        require(!exported.getJSONObject("controls").has("camera_stick"), "defaults omitted");
        Map<String, ControlAdjustment> loaded = ProfileDocument.read("on_foot", new JSONObject(exported.toString()), KINDS);
        ControlAdjustment axis = loaded.get("move_stick");
        require(axis.x == 115 && axis.y == -160 && axis.scale == .65f, "boundary geometry survives serialization");
        require(axis.sensitivity == 1.75f && axis.deadZone == .4f && axis.invertX && !axis.invertY,
            "independent axis overrides survive reload");
        require(axis.inputKind(ControlAdjustment.DYNAMIC) == ControlAdjustment.FIXED, "stick mode changes the native input kind");
        ControlAdjustment hide = loaded.get("jump");
        require(hide.hidden && hide.opacity == 64 && hide.tint.equals("#83AC5F") && hide.tintColor == 0xff83ac5f,
            "visibility and canonical accent survive reload");
    }

    private static void validation() throws JSONException {
        reject(document(3, "on_foot", new JSONObject()));
        reject(document(2, "plane", new JSONObject()));
        reject(document(2, "on_foot", new JSONObject().put("missing", new JSONObject())));
        reject(setting("jump", "opacity", 100.25));
        reject(setting("jump", "hidden", "true"));
        reject(setting("jump", "hidden", JSONObject.NULL));
        reject(setting("jump", "tint", "#00CCEE88"));
        reject(setting("jump", "sensitivity", 1));
        reject(setting("jump", "x", 116));
        reject(setting("move_stick", "sensitivity", .2));
        reject(setting("move_stick", "stick", "floating"));
        reject(setting("move_stick", "dead_zone", .41));
        reject(setting("move_stick", "invert_x", 1));
        reject(setting("power", "invert_y", false));
        reject(setting("dpad", "stick", "dynamic"));
        reject(setting("camera_stick", "dead_zone", .2));
        reject(setting("jump", "unsupported", true));
        reject(document(1, "on_foot", new JSONObject().put("jump", new JSONObject().put("hidden", true))));
    }

    private static void geometry() {
        LayoutBounds.Region jump = new LayoutBounds.Region(true, 70, 466, 66, 66);
        LayoutBounds.Region sprint = new LayoutBounds.Region(true, 147, 466, 66, 66);
        ControlAdjustment initial = ControlAdjustment.DEFAULT;
        LayoutBounds.Region a = jump.reference(initial);
        LayoutBounds.Region b = sprint.reference(initial);
        require(LayoutBounds.fits(Arrays.asList(a, b)), "default hitboxes fit");
        require(LayoutBounds.fits(Arrays.asList(jump.reference(initial.geometry(-11, 0, 1)), b)), "touching bounds fit");
        require(!LayoutBounds.fits(Arrays.asList(jump.reference(initial.geometry(-12, 0, 1)), b)), "overlap rejected");
        require(!LayoutBounds.fits(Collections.singletonList(jump.reference(initial.geometry(38, 0, 1)))), "right edge rejected");
        LayoutBounds.Region left = new LayoutBounds.Region(false, 335, 260, 60, 60);
        LayoutBounds.Region right = new LayoutBounds.Region(true, 310, 100, 60, 60);
        require(!LayoutBounds.fits(Arrays.asList(left.reference(initial.geometry(60, 0, 1)), right.reference(initial))),
            "opposite anchor order rejected before a wider viewport can introduce overlap");
    }

    private static void builtInLayouts(Path directory) throws IOException, JSONException {
        int count = 0;
        try (Stream<Path> files = Files.list(directory)) {
            Iterator<Path> paths = files.filter(path -> path.toString().endsWith(".json")).iterator();
            while (paths.hasNext()) {
                Path file = paths.next();
                JSONObject layout = new JSONObject(new String(Files.readAllBytes(file), StandardCharsets.UTF_8));
                List<LayoutBounds.Region> regions = new ArrayList<>();
                for (int i = 0; i < layout.getJSONArray("controls").length(); i++) {
                    JSONObject slot = layout.getJSONArray("controls").getJSONObject(i);
                    double hit = slot.getDouble("hit");
                    regions.add(new LayoutBounds.Region(slot.getString("anchor").equals("right"),
                        (float) slot.getDouble("x"), (float) slot.getDouble("y"),
                        (float) slot.optDouble("width", hit), (float) slot.optDouble("height", hit))
                        .reference(ControlAdjustment.DEFAULT));
                }
                require(LayoutBounds.fits(regions), "built-in hitboxes fit: " + file.getFileName());
                ++count;
            }
        }
        require(count > 0, "at least one built-in layout was tested");
        System.out.println("Built-in layouts accepted by Android geometry validator: " + count);
    }

    private static JSONObject setting(String action, String key, Object value) throws JSONException {
        return document(2, "on_foot", new JSONObject().put(action, new JSONObject().put(key, value)));
    }

    private static JSONObject document(int version, String profile, JSONObject controls) throws JSONException {
        return new JSONObject().put("version", version).put("profile", profile).put("controls", controls);
    }

    private static void reject(JSONObject document) throws JSONException {
        try {
            ProfileDocument.read("on_foot", document, KINDS);
        } catch (JSONException expected) {
            return;
        }
        throw new AssertionError("Invalid document was accepted: " + document);
    }

    private static void require(boolean condition, String explanation) {
        if (!condition) throw new AssertionError(explanation);
    }
}
