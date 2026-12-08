// reSA Android Evolved: execinfo.h para Bionic anterior a la API 33 (backtrace llega con Android 13).
// El port de sa_modern la usa en sus volcados de fallos; aqui la pila se recorre con el unwinder del NDK.
#pragma once

#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <unwind.h>

#ifdef __cplusplus
extern "C" {
#endif

struct resa_bt_estado {
    void** actual;
    void** fin;
};

static inline _Unwind_Reason_Code resa_bt_paso(struct _Unwind_Context* ctx, void* arg) {
    struct resa_bt_estado* e = (struct resa_bt_estado*)arg;
    uintptr_t pc = _Unwind_GetIP(ctx);
    if (pc) {
        if (e->actual == e->fin) {
            return _URC_END_OF_STACK;
        }
        *e->actual++ = (void*)pc;
    }
    return _URC_NO_REASON;
}

static inline int resa_backtrace(void** buffer, int size) {
    struct resa_bt_estado e = { buffer, buffer + size };
    _Unwind_Backtrace(resa_bt_paso, &e);
    return (int)(e.actual - buffer);
}

static inline char** resa_backtrace_symbols(void* const* buffer, int size) {
    (void)buffer;
    (void)size;
    return NULL;
}

static inline void resa_backtrace_symbols_fd(void* const* buffer, int size, int fd) {
    (void)buffer;
    (void)size;
    (void)fd;
}

#define backtrace resa_backtrace
#define backtrace_symbols resa_backtrace_symbols
#define backtrace_symbols_fd resa_backtrace_symbols_fd

#ifdef __cplusplus
}
#endif
