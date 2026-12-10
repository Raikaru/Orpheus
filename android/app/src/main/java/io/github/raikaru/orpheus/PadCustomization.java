package io.github.raikaru.orpheus;

import java.util.Locale;

/**
 * Device-independent custom pad settings: per-control position, size, opacity and visibility, the global opacity and whether the left control
 * is the stick (otherwise the d-pad). Coordinates are fractions of the safe area. One string, saved with the game's other settings
 * (input.touch_layout). Version 1 (no visibility, no stick mode) is still read.
 */
final class PadCustomization {
    static final int STICK = 0, DPAD = 1, CROSS = 2, CIRCLE = 3, TRIANGLE = 4, SQUARE = 5;
    static final int START = 6, SELECT = 7, L1 = 8, R1 = 9, L2 = 10, R2 = 11, CONFIG = 12, TOGGLE = 13, COUNT = 14;
    static final float MIN_SCALE = 0.5f, MAX_SCALE = 2f;
    final float[] x = new float[COUNT], y = new float[COUNT], scale = new float[COUNT], opacity = new float[COUNT];
    final boolean[] hidden = new boolean[COUNT];
    float globalOpacity = 1f;
    /** The left control is the analog stick (the d-pad is the default); one control switches between them. */
    boolean stickMode;

    PadCustomization() {
        for (int i = 0; i < COUNT; i++) {
            x[i] = y[i] = -1f; // use the current safe area's default position
            scale[i] = opacity[i] = 1f;
        }
    }

    static PadCustomization parse(String value) {
        PadCustomization result = new PadCustomization();
        if (value == null || value.isEmpty()) return result;
        try {
            String[] fields = value.split(",", -1);
            final boolean v2 = fields.length > 0 && fields[0].equals("2");
            final int head = v2 ? 3 : 2, per = v2 ? 5 : 4;
            if (fields.length != head + COUNT * per || !(v2 || fields[0].equals("1"))) return result;
            float global = Float.parseFloat(fields[1]);
            if (!valid(global, 0f, 1f)) return result;
            PadCustomization parsed = new PadCustomization();
            parsed.globalOpacity = global;
            if (v2) {
                if (!fields[2].equals("0") && !fields[2].equals("1")) return result;
                parsed.stickMode = fields[2].equals("1");
            }
            for (int i = 0; i < COUNT; i++) {
                int p = head + i * per;
                float x = Float.parseFloat(fields[p]), y = Float.parseFloat(fields[p + 1]);
                float scale = Float.parseFloat(fields[p + 2]), opacity = Float.parseFloat(fields[p + 3]);
                if (!((x == -1f && y == -1f) || (valid(x, 0f, 1f) && valid(y, 0f, 1f))) ||
                    !valid(scale, MIN_SCALE, MAX_SCALE) || !valid(opacity, 0f, 1f)) return result;
                if (v2) {
                    if (!fields[p + 4].equals("0") && !fields[p + 4].equals("1")) return result;
                    parsed.hidden[i] = fields[p + 4].equals("1");
                }
                parsed.x[i] = x; parsed.y[i] = y; parsed.scale[i] = scale; parsed.opacity[i] = opacity;
            }
            return parsed;
        } catch (NumberFormatException ex) {
            return result;
        }
    }

    /**
     * The saved layout string in the text of orpheus.ini (`touch_layout` under `[input]`), or "" when there is none. The game thread only hands it to the
     * pad after it has started, a second or more into the launch; the activity reads the file itself so the first draw is already the player's layout.
     */
    static String fromIni(String text) {
        if (text == null) return "";
        String section = "";
        for (String line : text.split("\n", -1)) {
            final String t = line.trim();
            if (t.startsWith("[")) {
                final int close = t.indexOf(']');
                section = close > 0 ? t.substring(1, close).trim().toLowerCase(Locale.ROOT) : "";
            } else if (section.equals("input") && !t.startsWith("#") && !t.startsWith(";")) {
                final int eq = t.indexOf('=');
                if (eq > 0 && t.substring(0, eq).trim().equalsIgnoreCase("touch_layout")) {
                    String value = t.substring(eq + 1);
                    for (int i = 1; i < value.length(); i++) { // an inline comment starts at a ; or # after a space or tab (the game's rule)
                        final char c = value.charAt(i);
                        if ((c == ';' || c == '#') && (value.charAt(i - 1) == ' ' || value.charAt(i - 1) == '	')) {
                            value = value.substring(0, i);
                            break;
                        }
                    }
                    return value.trim();
                }
            }
        }
        return "";
    }

    private static boolean valid(float value, float min, float max) {
        return !Float.isNaN(value) && !Float.isInfinite(value) && value >= min && value <= max;
    }

    String serialize() {
        StringBuilder out = new StringBuilder("2");
        out.append(String.format(Locale.US, ",%.3f,%d", globalOpacity, stickMode ? 1 : 0));
        for (int i = 0; i < COUNT; i++)
            out.append(String.format(Locale.US, ",%.3f,%.3f,%.3f,%.3f,%d", x[i], y[i], scale[i], opacity[i], hidden[i] ? 1 : 0));
        return out.toString();
    }

    /** What the left control is right now. With only one of the two shown, that one; with both shown, the toggle's choice; with neither, none. */
    boolean stickActive() { return !hidden[STICK] && (hidden[DPAD] || stickMode); }
    boolean dpadActive() { return !hidden[DPAD] && !stickActive(); }
    /** The toggle only means something while both left controls can be shown. */
    boolean toggleUsable() { return !hidden[TOGGLE] && !hidden[STICK] && !hidden[DPAD]; }

    static float clampCenter(float center, float halfSize, float start, float length) {
        if (length <= 2f * halfSize) return start + length / 2f;
        return Math.max(start + halfSize, Math.min(start + length - halfSize, center));
    }
}
