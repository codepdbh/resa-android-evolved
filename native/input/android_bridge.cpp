#include "touch_input.h"

#include <jni.h>

#ifdef TOUCHLAB_SELF_TEST
void test_touch_input();
#endif

using touch::Input;

namespace {
Input& input(jlong handle) { return *reinterpret_cast<Input*>(handle); }
}

extern "C" JNIEXPORT jlong JNICALL
Java_org_touchlab_evolved_NativeInput_create(JNIEnv*, jclass) {
    return reinterpret_cast<jlong>(new Input{});
}

extern "C" JNIEXPORT void JNICALL
Java_org_touchlab_evolved_NativeInput_destroy(JNIEnv*, jclass, jlong handle) {
    delete &input(handle);
}

extern "C" JNIEXPORT void JNICALL
Java_org_touchlab_evolved_NativeInput_configure(JNIEnv* env, jclass, jlong handle, jfloatArray data,
                                               jint delay, jint interval) {
    constexpr int stride = 9;
    const auto size = env->GetArrayLength(data);
    std::vector<jfloat> values(size);
    if (size) env->GetFloatArrayRegion(data, 0, size, values.data());
    if (env->ExceptionCheck()) return;
    std::vector<touch::Control> controls;
    controls.reserve(size / stride);
    for (int i = 0; i + stride <= size; i += stride) {
        controls.push_back({values[i], values[i + 1], values[i + 2], values[i + 3],
                            static_cast<touch::Kind>(static_cast<int>(values[i + 4])),
                            values[i + 5], values[i + 6], values[i + 7] != 0, values[i + 8] != 0});
    }
    input(handle).configure(controls, delay, interval);
}

extern "C" JNIEXPORT jboolean JNICALL
Java_org_touchlab_evolved_NativeInput_down(JNIEnv*, jclass, jlong handle, jint pointer, jfloat x, jfloat y, jlong time) {
    return input(handle).down(pointer, x, y, time);
}

extern "C" JNIEXPORT void JNICALL
Java_org_touchlab_evolved_NativeInput_move(JNIEnv*, jclass, jlong handle, jint pointer, jfloat x, jfloat y) {
    input(handle).move(pointer, x, y);
}

extern "C" JNIEXPORT void JNICALL
Java_org_touchlab_evolved_NativeInput_up(JNIEnv*, jclass, jlong handle, jint pointer, jboolean canceled) {
    input(handle).up(pointer, canceled);
}

extern "C" JNIEXPORT void JNICALL
Java_org_touchlab_evolved_NativeInput_cancel(JNIEnv*, jclass, jlong handle) {
    input(handle).cancel();
}

extern "C" JNIEXPORT void JNICALL
Java_org_touchlab_evolved_NativeInput_read(JNIEnv* env, jclass, jlong handle, jfloatArray frames, jlong time) {
    const auto size = env->GetArrayLength(frames);
    if (size == 0) return;
    auto* values = env->GetFloatArrayElements(frames, nullptr);
    if (!values) return;
    for (int i = 0; i + 3 < size; i += 4) {
        const auto sample = input(handle).sample(i / 4, time);
        values[i] = sample.x;
        values[i + 1] = sample.y;
        values[i + 2] = sample.captured ? 1.0f : 0.0f;
        values[i + 3] = static_cast<float>(sample.pulses);
    }
    env->ReleaseFloatArrayElements(frames, values, 0);
}

extern "C" JNIEXPORT jboolean JNICALL
Java_org_touchlab_evolved_NativeInput_test(JNIEnv*, jclass) {
#ifdef TOUCHLAB_SELF_TEST
    test_touch_input();
    return true;
#else
    return false;
#endif
}
