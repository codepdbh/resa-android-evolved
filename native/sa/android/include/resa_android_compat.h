// reSA Android Evolved: lo que el port de Linux de sa_modern usa y Bionic no tiene. Se incluye en todas las unidades
// (-include, native/sa/CMakeLists.txt).
#pragma once

#if defined(__ANDROID__)
#include <errno.h>
#include <pthread.h>

#ifdef __cplusplus
extern "C" {
#endif

// Bionic no cancela hilos. El port solo lo usa en TerminateThread, que llama CUserTracksStuff::CancelScan, y nada
// llama a esa: se informa de que no se pudo.
static inline int resa_pthread_cancel(pthread_t hilo) {
    (void)hilo;
    return ENOSYS;
}
#define pthread_cancel resa_pthread_cancel

#ifdef __cplusplus
}
#endif
#endif // __ANDROID__
