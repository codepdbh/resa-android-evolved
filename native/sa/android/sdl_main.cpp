// reSA Android Evolved: entrada del juego en Android.
//
// SDLActivity (Java) carga libSDL2.so y libmain.so y llama a SDL_main(argc, argv) en su hilo nativo. La main() del
// port de sa_modern (port/linux/platform/osw_linux.cpp) se compila aqui como gtasa_main (-Dmain=gtasa_main en
// native/sa/CMakeLists.txt). Los argumentos los pone SaActivity.getArguments() (--data <carpeta del juego>).
#include <SDL.h>
#include <android/log.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

int gtasa_main(int argc, char** argv);

namespace {
// stdout y stderr del juego hacia logcat (etiqueta reSA): el port informa por stderr (diagnostics:, errores)
int gTuberia[2];
void* Volcar(void*) {
    char linea[1024];
    FILE* f = fdopen(gTuberia[0], "r");
    while (f && fgets(linea, sizeof(linea), f)) {
        __android_log_write(ANDROID_LOG_INFO, "reSA", linea);
    }
    return nullptr;
}
void RedirigirSalida() {
    setvbuf(stdout, nullptr, _IOLBF, 0);
    setvbuf(stderr, nullptr, _IONBF, 0);
    if (pipe(gTuberia) != 0) {
        return;
    }
    dup2(gTuberia[1], 1);
    dup2(gTuberia[1], 2);
    pthread_t hilo;
    pthread_create(&hilo, nullptr, Volcar, nullptr);
    pthread_detach(hilo);
}

char gDatos[1024] = "/sdcard/reSA";

// Carpeta de usuario (partidas, ajustes): <datos>/Usuario, si no la fija GTASA_USER_DIR. En Android no hay $HOME.
void CarpetaUsuario(int argc, char** argv) {
    for (int i = 1; i + 1 < argc; i++) {
        if (strcmp(argv[i], "--data") == 0) {
            snprintf(gDatos, sizeof(gDatos), "%s", argv[i + 1]);
            if (getenv("GTASA_USER_DIR")) {
                return;
            }
            char ruta[1024];
            snprintf(ruta, sizeof(ruta), "%s/Usuario", argv[i + 1]);
            mkdir(ruta, 0775);
            setenv("GTASA_USER_DIR", ruta, 1);
            return;
        }
    }
}
} // namespace

// La carpeta de datos del juego (--data): la de CLEO cuelga de ella
extern "C" const char* resa_carpeta_datos() {
    return gDatos;
}

extern "C" void resa_mando_tactil_crear();

extern "C" __attribute__((visibility("default"))) int SDL_main(int argc, char** argv) {
    RedirigirSalida();
    CarpetaUsuario(argc, argv);
    // Sin la ventana de seleccion de PC (en el movil no hay nada que elegir): GL ES 2 directo
    setenv("GTASA_PORT_SELECT", "skip", 0);
    setenv("GTASA_RENDERER", "gles2", 0);
    // Mandos: ni el acelerometro ni el lector de huellas (uinput-fpc, 0000:0000) son mandos; el tactil es el primero
    SDL_SetHint(SDL_HINT_ACCELEROMETER_AS_JOYSTICK, "0");
    SDL_SetHint(SDL_HINT_GAMECONTROLLER_IGNORE_DEVICES, "0x0000/0x0000");
    // Los toques que no son botones llegan al juego como raton (el menu de PC), no como dedos
    SDL_SetHint(SDL_HINT_TOUCH_MOUSE_EVENTS, "1");
    resa_mando_tactil_crear();
    __android_log_print(ANDROID_LOG_INFO, "reSA", "reSA Android Evolved (sa_modern): %d argumentos", argc);
    return gtasa_main(argc, argv);
}
