// Minimal Jumi-original AIDL interface for the founder-approved opt-in
// Wireless Debugging shell-uid (2000) helper (no root, no Shizuku).
// Modeled after Mika's IMikaShell.aidl (Apache-2.0, wangzan101/Mika),
// restricted strictly to display lifecycle and gated input ops.
// Deliberately omits arbitrary shell command execution and clipboard mutation.

package dev.jumi.voice.phonecontrol.shell;

import android.view.Surface;

interface IJumiShell {
    int createDisplay(in Surface surface, int width, int height, int dpi) = 1;
    boolean resizeDisplay(int displayId, in Surface surface, int width, int height, int dpi) = 2;
    void releaseDisplay(int displayId) = 3;
    // 0=started, 1=app in foreground on main screen (skipped), 2=no launcher, 3=error
    int startApp(int displayId, String packageName) = 4;
    boolean injectTap(int displayId, int x, int y) = 5;
    boolean injectKey(int displayId, int keyCode) = 6;
    // Returns [uid, pid]; caller verifies uid == 2000 (shell) before trusting binder.
    int[] identity() = 7;
    void releaseAll() = 8;
}
