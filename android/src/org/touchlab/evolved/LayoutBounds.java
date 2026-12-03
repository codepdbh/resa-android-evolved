package org.touchlab.evolved;

import java.util.List;

final class LayoutBounds {
    static final float WIDTH = 700, HEIGHT = 540;

    static final class Region {
        final boolean right;
        final float x, y, width, height;

        Region(boolean right, float x, float y, float width, float height) {
            this.right = right;
            this.x = x;
            this.y = y;
            this.width = width;
            this.height = height;
        }

        Region reference(ControlAdjustment value) {
            return new Region(right, centerX(WIDTH, right, x, value.x), y + value.y,
                width * value.scale, height * value.scale);
        }
    }

    static float centerX(float available, boolean right, float offset, float delta) {
        return (right ? available - offset : offset) + delta;
    }

    static boolean fits(List<Region> regions) {
        for (int i = 0; i < regions.size(); i++) {
            Region current = regions.get(i);
            if (current.x - current.width / 2 < 0 || current.x + current.width / 2 > WIDTH ||
                current.y - current.height / 2 < 0 || current.y + current.height / 2 > HEIGHT) return false;
            for (int j = i + 1; j < regions.size(); j++) {
                Region other = regions.get(j);
                if (Math.abs(current.x - other.x) < (current.width + other.width) / 2 &&
                    Math.abs(current.y - other.y) < (current.height + other.height) / 2) return false;
                // Opposite anchors must preserve order at the narrowest width and at every wider aspect ratio.
                if (current.right != other.right && (current.right ? current.x <= other.x : current.x >= other.x)) return false;
            }
        }
        return true;
    }
}
