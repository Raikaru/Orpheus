package io.github.raikaru.orpheus;

import java.util.ArrayList;
import java.util.List;

/** Who may set the game's environment. The launcher is exported and hands its extras to the game, so any app could send env, env0, env1,
 * ... (one NAME=VALUE each). A release takes them, and iso and elf, only from a start under the manifest's alias for tools
 * (docs/platform/android.md "Testing"; tools/p3/tests/android_launch_test.py). */
final class LaunchEnv {
    /** That alias of the launcher: it asks for android.permission.DUMP, which adb's shell holds and an ordinary app cannot. */
    static final String TOOLS_ALIAS = "io.github.raikaru.orpheus.OrpheusTools";

    private LaunchEnv() {}

    /** The extras among keys that a build of this kind does not take, for a launcher started as launchedAs: env*, iso and elf. */
    static List<String> closed(boolean debuggable, String launchedAs, Iterable<String> keys) {
        final List<String> out = new ArrayList<>();
        if (!debuggable && !TOOLS_ALIAS.equals(launchedAs))
            for (String key : keys) if (key.startsWith("env") || key.equals("iso") || key.equals("elf")) out.add(key);
        return out;
    }
}
