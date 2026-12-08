// reSA Android Evolved: entrada del juego en Android.
//
// SDLActivity (Java) carga libSDL2.so y libmain.so y llama a SDL_main(argc, argv) en su hilo nativo. La main() del
// port de sa_modern (port/linux/platform/osw_linux.cpp) se compila aqui como gtasa_main (-Dmain=gtasa_main en
// native/sa/CMakeLists.txt). Los argumentos los pone SaActivity.getArguments() (--data <carpeta del juego>).
#include <SDL.h>
#include <android/log.h>
#include <dlfcn.h>
#include <fcntl.h>
#include <pthread.h>
#include <signal.h>
#include <unwind.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

int gtasa_main(int argc, char** argv);

namespace {
// stdout y stderr del juego hacia logcat (etiqueta reSA): el port informa por stderr (diagnostics:, errores)
// y tambien a <datos>/logs/ultimo.log, para el informe de fallos (InformeFallos.java)
int gTuberia[2];
int gLog = -1;
void* Volcar(void*) {
    char linea[1024];
    FILE* f = fdopen(gTuberia[0], "r");
    while (f && fgets(linea, sizeof(linea), f)) {
        __android_log_write(ANDROID_LOG_INFO, "reSA", linea);
        if (gLog >= 0) {
            write(gLog, linea, strlen(linea));
        }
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
// ---- los fallos: la senal y la pila al log, y la marca <datos>/logs/fallo para el siguiente arranque ----

char gMarcaFallo[1100];

void Escribir(const char* t) {
    if (gLog >= 0) {
        write(gLog, t, strlen(t));
    }
    __android_log_write(ANDROID_LOG_ERROR, "reSA", t);
}

struct Pila {
    void* direcciones[48];
    int n;
};

_Unwind_Reason_Code Paso(struct _Unwind_Context* contexto, void* datos) {
    Pila* pila = static_cast<Pila*>(datos);
    uintptr_t pc = _Unwind_GetIP(contexto);
    if (pc && pila->n < 48) {
        pila->direcciones[pila->n++] = reinterpret_cast<void*>(pc);
    }
    return pila->n < 48 ? _URC_NO_REASON : _URC_END_OF_STACK;
}

void Fallo(int senal, siginfo_t* info, void*) {
    char t[512];
    const char* nombre = senal == SIGSEGV ? "SIGSEGV" : senal == SIGABRT ? "SIGABRT" : senal == SIGBUS ? "SIGBUS"
                       : senal == SIGFPE ? "SIGFPE" : senal == SIGILL ? "SIGILL" : "?";
    snprintf(t, sizeof(t), "\n*** FALLO: senal %d (%s), direccion %p ***\n", senal, nombre, info ? info->si_addr : nullptr);
    Escribir(t);
    Pila pila = {};
    _Unwind_Backtrace(Paso, &pila);
    for (int i = 0; i < pila.n; i++) {
        Dl_info d = {};
        if (dladdr(pila.direcciones[i], &d) && d.dli_fname) {
            const char* modulo = strrchr(d.dli_fname, '/');
            snprintf(t, sizeof(t), "  #%02d %s+0x%lx %s\n", i, modulo ? modulo + 1 : d.dli_fname,
                     (unsigned long)((char*)pila.direcciones[i] - (char*)d.dli_fbase), d.dli_sname ? d.dli_sname : "");
        } else {
            snprintf(t, sizeof(t), "  #%02d %p\n", i, pila.direcciones[i]);
        }
        Escribir(t);
    }
    if (gLog >= 0) {
        fsync(gLog);
    }
    int marca = open(gMarcaFallo, O_WRONLY | O_CREAT | O_TRUNC, 0644);
    if (marca >= 0) {
        write(marca, nombre, strlen(nombre));
        close(marca);
    }
    // lo de siempre despues: el volcado del sistema (tombstone) y el cierre
    signal(senal, SIG_DFL);
    raise(senal);
}

void PrepararLog() {
    char carpeta[1100], ruta[1100], anterior[1100];
    snprintf(carpeta, sizeof(carpeta), "%s/logs", gDatos);
    mkdir(carpeta, 0775);
    snprintf(ruta, sizeof(ruta), "%s/ultimo.log", carpeta);
    snprintf(anterior, sizeof(anterior), "%s/anterior.log", carpeta);
    rename(ruta, anterior);
    gLog = open(ruta, O_WRONLY | O_CREAT | O_TRUNC | O_APPEND, 0644);
    snprintf(gMarcaFallo, sizeof(gMarcaFallo), "%s/fallo", carpeta);
    static char pilaAlterna[64 * 1024];
    stack_t alterna = {};
    alterna.ss_sp = pilaAlterna;
    alterna.ss_size = sizeof(pilaAlterna);
    sigaltstack(&alterna, nullptr);
    struct sigaction accion = {};
    accion.sa_sigaction = Fallo;
    accion.sa_flags = SA_SIGINFO | SA_ONSTACK;
    sigemptyset(&accion.sa_mask);
    int senales[] = {SIGSEGV, SIGABRT, SIGBUS, SIGFPE, SIGILL};
    for (int s : senales) {
        sigaction(s, &accion, nullptr);
    }
}
} // namespace

// La carpeta de datos del juego (--data): la de CLEO cuelga de ella
extern "C" const char* resa_carpeta_datos() {
    return gDatos;
}

extern "C" void resa_mando_tactil_crear();
void PortHangWaitForUser(bool waiting);

// En segundo plano SDL deja el hilo del juego parado en SDL_PollEvent hasta volver: no es un cuelgue, y el watchdog
// de sa_modern no debe contarlo (escribia un hang-*.txt cada vez que se cambiaba de app mas de 10 s)
static int VigiaSegundoPlano(void*, SDL_Event* evento) {
    static volatile int fuera = 0;
    if (evento->type == SDL_APP_WILLENTERBACKGROUND) {
        if (__atomic_exchange_n(&fuera, 1, __ATOMIC_ACQ_REL) == 0)
            PortHangWaitForUser(true);
    } else if (evento->type == SDL_APP_DIDENTERFOREGROUND) {
        if (__atomic_exchange_n(&fuera, 0, __ATOMIC_ACQ_REL) == 1)
            PortHangWaitForUser(false);
    }
    return 1;
}

extern "C" __attribute__((visibility("default"))) int SDL_main(int argc, char** argv) {
    RedirigirSalida();
    CarpetaUsuario(argc, argv);
    PrepararLog();
    // Sin la ventana de seleccion de PC (en el movil no hay nada que elegir): GL ES 2 directo
    setenv("GTASA_PORT_SELECT", "skip", 0);
    setenv("GTASA_RENDERER", "gles2", 0);
    // Mandos: ni el acelerometro ni el lector de huellas (uinput-fpc, 0000:0000) son mandos; el tactil es el primero
    SDL_SetHint(SDL_HINT_ACCELEROMETER_AS_JOYSTICK, "0");
    SDL_SetHint(SDL_HINT_GAMECONTROLLER_IGNORE_DEVICES, "0x0000/0x0000");
    // Los toques que no son botones llegan al juego como raton (el menu de PC), no como dedos
    SDL_SetHint(SDL_HINT_TOUCH_MOUSE_EVENTS, "1");
    resa_mando_tactil_crear();
    SDL_AddEventWatch(VigiaSegundoPlano, nullptr);
    __android_log_print(ANDROID_LOG_INFO, "reSA", "reSA Android Evolved (sa_modern): %d argumentos", argc);
    return gtasa_main(argc, argv);
}
