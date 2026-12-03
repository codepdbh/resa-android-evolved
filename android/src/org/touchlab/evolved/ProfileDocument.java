package org.touchlab.evolved;

import org.json.JSONException;
import org.json.JSONObject;

import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.Map;

final class ProfileDocument {
    static final int VERSION = 2;

    static JSONObject encode(String profile, Map<String, ControlAdjustment> adjustments) throws JSONException {
        JSONObject controls = new JSONObject();
        for (Map.Entry<String, ControlAdjustment> entry : adjustments.entrySet()) {
            JSONObject adjustment = entry.getValue().json();
            if (adjustment.length() != 0) controls.put(entry.getKey(), adjustment);
        }
        return new JSONObject().put("version", VERSION).put("profile", profile).put("controls", controls);
    }

    static Map<String, ControlAdjustment> read(String profile, JSONObject document, Map<String, Integer> kinds)
        throws JSONException {
        Object versionValue = document.get("version");
        if (!(versionValue instanceof Number)) throw new JSONException("Profile version must be a number");
        double version = ((Number) versionValue).doubleValue();
        if (version != 1 && version != VERSION) throw new JSONException("Unsupported profile version");
        if (!profile.equals(document.get("profile"))) throw new JSONException("Choose the exported profile before importing");
        return readControls(document.getJSONObject("controls"), kinds, (int) version);
    }

    static Map<String, ControlAdjustment> readStored(String profile, JSONObject stored, Map<String, Integer> kinds)
        throws JSONException {
        if (stored.has("version")) return read(profile, stored, kinds);
        return readControls(stored, kinds, 1);
    }

    private static Map<String, ControlAdjustment> readControls(JSONObject controls, Map<String, Integer> kinds, int version)
        throws JSONException {
        Map<String, ControlAdjustment> adjustments = new LinkedHashMap<>();
        for (Iterator<String> keys = controls.keys(); keys.hasNext();) {
            String id = keys.next();
            Integer kind = kinds.get(id);
            if (kind == null) throw new JSONException("Unknown control: " + id);
            adjustments.put(id, ControlAdjustment.parse(controls.getJSONObject(id), kind, version));
        }
        return adjustments;
    }

    private ProfileDocument() {}
}
