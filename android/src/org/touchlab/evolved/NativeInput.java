package org.touchlab.evolved;

final class NativeInput {
    static { System.loadLibrary("touchlab"); }

    static native long create();
    static native void destroy(long handle);
    static native void configure(long handle, float[] controls, int delay, int interval);
    static native boolean down(long handle, int pointer, float x, float y, long time);
    static native void move(long handle, int pointer, float x, float y);
    static native void up(long handle, int pointer, boolean canceled);
    static native void cancel(long handle);
    static native void read(long handle, float[] frames, long time);
    static native boolean test();

    private NativeInput() {}
}
