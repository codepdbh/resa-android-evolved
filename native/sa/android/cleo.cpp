// reSA Android Evolved: CLEO para el motor de sa_modern.
//
// Los scripts CLEO (.cs de <datos>/cleo) son codigo SCM de un hilo, con saltos negativos relativos a su inicio: el
// interprete de sa_modern ya los entiende asi (CRunningScript::UpdatePC con BaseAddressOfThisScript), de modo que se
// cargan en memoria propia y se arrancan como un script mas. Las ordenes propias de CLEO (0A8C en adelante, donde
// acaban las del juego) se atienden aqui (ResaCleoComando, desde ProcessOneCommand).
//
// Limites, por ser otro motor y de 64 bits:
//   - no hay memoria del gta_sa.exe de PC: leer y escribir memoria (0A8C, 0A8D), llamar funciones (0AA5-0AA8) y las
//     bibliotecas (.asi, .dll: 0AA2) no hacen nada; los punteros (0A96-0A98, 0AC6, 0AC7, 0AEA-0AEC) son asas;
//   - las teclas de PC (0AB0) son las de los botones extra que el jugador pone en el editor del mando tactil;
//   - los scripts CLEO no se guardan en la partida (como en CLEO): vuelven a arrancar al cargar.
// Una orden que no se conoce termina ese script (no se sabe cuantos parametros saltar), con una linea en el log.
//
// Codigo del juego: C++98 con las cabeceras de sa_modern.
#include "Control/script.h"
#include "Control/commands.h"
#include "FrontEnd/hud.h"
#include "Text/messages.h"
#include "Text/text.h"
#include "Core/Timer.h"

#include <android/log.h>
#include <dirent.h>
#include <errno.h>
#include <fnmatch.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/stat.h>

#include <algorithm>
#include <map>
#include <string>
#include <vector>

#define LOG(...) __android_log_print(ANDROID_LOG_INFO, "reSA", __VA_ARGS__)

extern "C" const char *resa_carpeta_datos();

namespace {

const int PRIMERA_ORDEN_CLEO = 0x0A8C;
const int MAX_TEXTO = 256;

// ---- los scripts CLEO: su codigo, que slots del juego son de CLEO y su pila de cleo_call ----

struct Llamada
{
    UInt8 *retorno;
    Int32 locales[NUM_LOCAL_VARIABLES];
};

struct EstadoScript
{
    bool cleo;
    std::vector<Llamada> pila;
};

EstadoScript estados[NUM_SCRIPTS];
std::vector<UInt8 *> codigos;  // liberados al reiniciar los scripts (nueva partida, cargar)
bool pendiente;                // arrancar los de la carpeta en el proximo CTheScripts::Process
Int32 compartidas[0x400];      // 0AB3, 0AB4
std::string carpetaActual;     // 0A99

EstadoScript *Estado(CRunningScript *s)
{
    int i = (int)(s - CTheScripts::ScriptsArray);
    return i >= 0 && i < NUM_SCRIPTS ? &estados[i] : NULL;
}

std::string CarpetaCleo()
{
    return std::string(resa_carpeta_datos()) + "/cleo";
}

std::string CarpetaUsuario()
{
    const char *u = getenv("GTASA_USER_DIR");
    return u ? u : resa_carpeta_datos();
}

// Una ruta de un script: relativa a la carpeta de 0A99 (la del juego al empezar); "cleo\x.cs" con barras de Windows
std::string Ruta(const char *nombre)
{
    std::string n(nombre);
    for (size_t i = 0; i < n.size(); i++)
        if (n[i] == '\\')
            n[i] = '/';
    if (!n.empty() && n[0] == '/')
        return n;
    std::string base = carpetaActual.empty() ? std::string(resa_carpeta_datos()) : carpetaActual;
    return base + "/" + n;
}

// ---- asas: lo que en CLEO de PC eran punteros de 32 bits ----

std::map<Int32, std::string> textos;  // buferes de texto (0AC8, 0AD3 sobre una variable entera)
std::map<Int32, FILE *> archivos;
std::map<Int32, DIR *> busquedas;
std::map<Int32, std::string> patrones;
Int32 siguienteAsa = 0x7E000001;

Int32 NuevaAsa()
{
    return siguienteAsa++;
}

// ---- parametros ----

bool EsTexto(Int8 tipo)
{
    return tipo >= ARGLIST_TEXT_LABEL && tipo <= ARGLIST_LOCAL_TEXT_LABEL16_ARRAY;
}

Int8 Tipo(CRunningScript *s)
{
    return (Int8)*s->PCPointer;
}

Int32 Entero(CRunningScript *s)
{
    s->CollectParameters(1);
    return ScriptParams[0];
}

float Real(CRunningScript *s)
{
    Int32 v = Entero(s);
    float f;
    memcpy(&f, &v, sizeof(f));
    return f;
}

// Un texto: literal o variable de texto, o una variable entera con un asa de bufer
void Texto(CRunningScript *s, char *destino, int max)
{
    memset(destino, 0, max);
    if (EsTexto(Tipo(s))) {
        s->ReadTextLabelFromScript(destino, (UInt8)(max - 1 > 255 ? 255 : max - 1));
        destino[max - 1] = 0;
        return;
    }
    Int32 asa = Entero(s);
    std::map<Int32, std::string>::iterator t = textos.find(asa);
    if (t != textos.end())
        strncpy(destino, t->second.c_str(), max - 1);
}

// Escribe un texto en el parametro de salida: una variable de texto (s$, v$) o una entera (un asa de bufer)
void GuardarTexto(CRunningScript *s, const char *valor)
{
    Int8 tipo = Tipo(s);
    if (tipo == ARGLIST_GLOBAL_TEXT_LABEL_VARIABLE || tipo == ARGLIST_LOCAL_TEXT_LABEL_VARIABLE ||
        tipo == ARGLIST_GLOBAL_TEXT_LABEL_ARRAY || tipo == ARGLIST_LOCAL_TEXT_LABEL_ARRAY) {
        char *p = (char *)s->GetPointerToScriptVariable(0);
        strncpy(p, valor, SCRIPT_TEXT_LABEL_LENGTH);
        return;
    }
    if (tipo == ARGLIST_GLOBAL_TEXT_LABEL16_VARIABLE || tipo == ARGLIST_LOCAL_TEXT_LABEL16_VARIABLE ||
        tipo == ARGLIST_GLOBAL_TEXT_LABEL16_ARRAY || tipo == ARGLIST_LOCAL_TEXT_LABEL16_ARRAY) {
        char *p = (char *)s->GetPointerToScriptVariable(0);
        strncpy(p, valor, SCRIPT_TEXT_LABEL16_LENGTH);
        return;
    }
    Int32 *var = s->GetPointerToScriptVariable(0);
    if (textos.find(*var) == textos.end())
        *var = NuevaAsa();
    textos[*var] = valor;
}

void GuardarEntero(CRunningScript *s, Int32 v)
{
    ScriptParams[0] = v;
    s->StoreParameters(1);
}

void GuardarReal(CRunningScript *s, float f)
{
    memcpy(&ScriptParams[0], &f, sizeof(f));
    s->StoreParameters(1);
}

// Salta los parametros variables hasta el fin de la lista (ARGLIST_END)
void SaltarHastaFin(CRunningScript *s)
{
    char tmp[MAX_TEXTO];
    while (Tipo(s) != ARGLIST_END) {
        if (EsTexto(Tipo(s)))
            Texto(s, tmp, sizeof(tmp));
        else
            Entero(s);
    }
    s->PCPointer++;
}

void SaltarEnteros(CRunningScript *s, int n)
{
    for (int i = 0; i < n; i++)
        Entero(s);
}

// printf con los parametros del script, hasta ARGLIST_END
std::string Formatear(CRunningScript *s, const char *formato)
{
    std::string r;
    for (const char *p = formato; *p; p++) {
        if (*p != '%') {
            r += *p;
            continue;
        }
        if (p[1] == '%') {
            r += '%';
            p++;
            continue;
        }
        // la especificacion entera: %[-+ 0#][ancho][.precision]tipo
        std::string spec = "%";
        p++;
        while (*p && strchr("-+ 0#.0123456789", *p))
            spec += *p++;
        while (*p && strchr("hlL", *p))
            p++;
        if (!*p)
            break;
        char tipo = *p;
        char buf[MAX_TEXTO];
        if (Tipo(s) == ARGLIST_END) {
            r += spec + tipo;
            continue;
        }
        if (tipo == 's') {
            char t[MAX_TEXTO];
            Texto(s, t, sizeof(t));
            snprintf(buf, sizeof(buf), (spec + "s").c_str(), t);
        } else if (tipo == 'f' || tipo == 'g' || tipo == 'e' || tipo == 'F' || tipo == 'G' || tipo == 'E') {
            snprintf(buf, sizeof(buf), (spec + tipo).c_str(), (double)Real(s));
        } else if (tipo == 'c') {
            snprintf(buf, sizeof(buf), (spec + "c").c_str(), (int)Entero(s));
        } else if (tipo == 'p') {
            snprintf(buf, sizeof(buf), "%08X", (unsigned)Entero(s));
        } else {
            snprintf(buf, sizeof(buf), (spec + tipo).c_str(), (int)Entero(s));
        }
        r += buf;
    }
    // lo que sobre, hasta el fin de la lista
    SaltarHastaFin(s);
    return r;
}

// Los textos que se ensenan se quedan con el puntero: buferes que duran
const char *Duradero(const std::string &t)
{
    static std::string anillo[32];
    static int i;
    i = (i + 1) % 32;
    anillo[i] = t;
    return anillo[i].c_str();
}

// ---- GXT propios (0ADF) ----

std::map<std::string, std::string> gxt;

// ---- arrancar los scripts de la carpeta ----

UInt8 *LeerArchivo(const std::string &ruta, long *tam)
{
    FILE *f = fopen(ruta.c_str(), "rb");
    if (!f)
        return NULL;
    fseek(f, 0, SEEK_END);
    *tam = ftell(f);
    fseek(f, 0, SEEK_SET);
    if (*tam <= 0) {
        fclose(f);
        return NULL;
    }
    // un margen de ceros al final: un script que se sale de su codigo lee 0000 (NOP) y no memoria ajena
    UInt8 *codigo = (UInt8 *)calloc(1, *tam + 64);
    size_t leido = fread(codigo, 1, *tam, f);
    fclose(f);
    if ((long)leido != *tam) {
        free(codigo);
        return NULL;
    }
    return codigo;
}

CRunningScript *Arrancar(const std::string &ruta)
{
    long tam = 0;
    UInt8 *codigo = LeerArchivo(ruta, &tam);
    if (!codigo) {
        LOG("cleo: no se pudo leer %s", ruta.c_str());
        return NULL;
    }
    CRunningScript *s = CTheScripts::StartNewScript(codigo);
    if (!s) {
        LOG("cleo: no quedan scripts libres para %s", ruta.c_str());
        free(codigo);
        return NULL;
    }
    codigos.push_back(codigo);
    s->BaseAddressOfThisScript = codigo;
    // el nombre: el del archivo sin extension, 7 letras como CLEO
    std::string nombre = ruta.substr(ruta.find_last_of('/') + 1);
    size_t punto = nombre.find('.');
    if (punto != std::string::npos)
        nombre = nombre.substr(0, punto);
    memset(s->ScriptName, 0, sizeof(s->ScriptName));
    strncpy(s->ScriptName, nombre.c_str(), SCRIPT_TEXT_LABEL_LENGTH - 1);
    EstadoScript *e = Estado(s);
    if (e) {
        e->cleo = true;
        e->pila.clear();
    }
    LOG("cleo: %s (%ld bytes)", ruta.c_str(), tam);
    return s;
}

void ArrancarCarpeta()
{
    std::string dir = CarpetaCleo();
    DIR *d = opendir(dir.c_str());
    if (!d)
        return;
    std::vector<std::string> nombres;
    for (struct dirent *e; (e = readdir(d)) != NULL;) {
        std::string n = e->d_name;
        if (n.size() > 3 && (strcasecmp(n.c_str() + n.size() - 3, ".cs") == 0 ||
                             (n.size() > 4 && strcasecmp(n.c_str() + n.size() - 4, ".csa") == 0)))
            nombres.push_back(n);
    }
    closedir(d);
    std::sort(nombres.begin(), nombres.end());
    for (size_t i = 0; i < nombres.size(); i++)
        Arrancar(dir + "/" + nombres[i]);
    if (!nombres.empty())
        LOG("cleo: %d scripts en %s", (int)nombres.size(), dir.c_str());
}

Int8 Terminar(CRunningScript *s)
{
    return s->ProcessCommands0To99(COMMAND_TERMINATE_THIS_SCRIPT);
}

}  // namespace

// ---- las teclas de PC de los botones extra (MandoTactil.java, desde el hilo de la interfaz) ----

namespace {
volatile unsigned char teclas[256];  // cuantas veces esta abajo cada codigo virtual de Windows
}

extern "C" void resa_cleo_tecla(int vk, int abajo)
{
    if (vk <= 0 || vk > 255)
        return;
    // Shift, Ctrl y Alt valen tambien como los de la izquierda (VK_LSHIFT...), que algunos mods preguntan
    int pares[2] = {vk, vk == 0x10 ? 0xA0 : vk == 0x11 ? 0xA2 : vk == 0x12 ? 0xA4 : 0};
    for (int i = 0; i < 2; i++) {
        int k = pares[i];
        if (k == 0)
            continue;
        if (abajo)
            teclas[k]++;
        else if (teclas[k] > 0)
            teclas[k]--;
    }
}

// ---- lo que llama el juego (los parches de sa_modern) ----

// CTheScripts::Init: una partida nueva o cargada; los scripts de antes ya no estan
void ResaCleoReiniciar()
{
    for (int i = 0; i < NUM_SCRIPTS; i++) {
        estados[i].cleo = false;
        estados[i].pila.clear();
    }
    // Init ya vacio todos los slots: el codigo de antes no lo usa nadie
    for (size_t i = 0; i < codigos.size(); i++)
        free(codigos[i]);
    codigos.clear();
    pendiente = true;
    carpetaActual.clear();
}

// CTheScripts::Process, al principio: con la partida ya en marcha (cargada) se arrancan los de la carpeta
void ResaCleoProcesar()
{
    if (!pendiente)
        return;
    pendiente = false;
    ArrancarCarpeta();
}

// CRunningScript::Init: un slot se usa de nuevo
void ResaCleoOlvidar(CRunningScript *s)
{
    EstadoScript *e = Estado(s);
    if (e) {
        e->cleo = false;
        e->pila.clear();
    }
}

// CTheScripts::Save: los de CLEO no van en la partida
bool ResaCleoEsScript(CRunningScript *s)
{
    EstadoScript *e = Estado(s);
    return e && e->cleo;
}

// CText::Get: los textos de 0ADF primero
const char *ResaCleoTexto(const char *clave)
{
    if (gxt.empty())
        return NULL;
    std::map<std::string, std::string>::iterator t = gxt.find(clave);
    return t != gxt.end() ? t->second.c_str() : NULL;
}

// CRunningScript::ProcessOneCommand: las ordenes de CLEO. true si era una (resultado en *r)
bool ResaCleoComando(CRunningScript *s, Int32 orden, Int8 *r)
{
    if (orden < PRIMERA_ORDEN_CLEO)
        return false;
    *r = 0;
    char t1[MAX_TEXTO], t2[MAX_TEXTO];
    switch (orden) {
    case 0x0A8C:  // write_memory addr size value virtual_protect
        SaltarEnteros(s, 4);
        return true;
    case 0x0A8D:  // read_memory addr size virtual_protect -> var
        SaltarEnteros(s, 3);
        GuardarEntero(s, 0);
        return true;
    case 0x0A8E: {  // a = b + c (enteros)
        Int32 a = Entero(s), b = Entero(s);
        GuardarEntero(s, a + b);
        return true;
    }
    case 0x0A8F: {
        Int32 a = Entero(s), b = Entero(s);
        GuardarEntero(s, a - b);
        return true;
    }
    case 0x0A90: {
        Int32 a = Entero(s), b = Entero(s);
        GuardarEntero(s, a * b);
        return true;
    }
    case 0x0A91: {
        Int32 a = Entero(s), b = Entero(s);
        GuardarEntero(s, b ? a / b : 0);
        return true;
    }
    case 0x0A92:    // create_custom_thread "archivo" args...
    case 0x0A94: {  // start_custom_mission "archivo" args... (como un hilo)
        Texto(s, t1, sizeof(t1));
        std::string ruta = std::string(t1);
        if (ruta.find('.') == std::string::npos)
            ruta += orden == 0x0A94 ? ".cm" : ".cs";
        std::string completa = ruta[0] == '/' ? ruta : CarpetaCleo() + "/" + ruta;
        CRunningScript *nuevo = Arrancar(completa);
        int i = 0;
        while (Tipo(s) != ARGLIST_END) {
            Int32 v;
            if (EsTexto(Tipo(s))) {
                Texto(s, t2, sizeof(t2));
                v = NuevaAsa();
                textos[v] = t2;
            } else {
                v = Entero(s);
            }
            if (nuevo && i < NUM_LOCAL_VARIABLES)
                nuevo->Locals[i++] = v;
        }
        s->PCPointer++;
        return true;
    }
    case 0x0A93:  // end_custom_thread
        *r = Terminar(s);
        return true;
    case 0x0A95:  // enable_thread_saving
        return true;
    case 0x0A96:  // get_ped_pointer / car / object: el asa del juego vale como "puntero"
    case 0x0A97:
    case 0x0A98:
    case 0x0AEA:  // y al reves
    case 0x0AEB:
    case 0x0AEC:
        GuardarEntero(s, Entero(s));
        return true;
    case 0x0A99:  // chdir 0 (juego) / 1 (usuario) / "ruta"
        if (EsTexto(Tipo(s))) {
            Texto(s, t1, sizeof(t1));
            carpetaActual = Ruta(t1);
        } else {
            carpetaActual = Entero(s) == 1 ? CarpetaUsuario() : std::string(resa_carpeta_datos());
        }
        return true;
    case 0x0A9A: {  // open_file "nombre" mode -> handle
        Texto(s, t1, sizeof(t1));
        Int32 modo = 0;
        if (EsTexto(Tipo(s)))
            Texto(s, t2, sizeof(t2));
        else {
            modo = Entero(s);
            // CLEO de PC: el modo es un texto en memoria ("rt", "wb"...); aqui como asa o, si no, lectura
            std::map<Int32, std::string>::iterator m = textos.find(modo);
            strncpy(t2, m != textos.end() ? m->second.c_str() : "rb", sizeof(t2) - 1);
        }
        FILE *f = fopen(Ruta(t1).c_str(), t2);
        Int32 asa = 0;
        if (f) {
            asa = NuevaAsa();
            archivos[asa] = f;
        }
        GuardarEntero(s, asa);
        s->UpdateCompareFlag(f != NULL);
        return true;
    }
    case 0x0A9B: {  // close_file
        Int32 asa = Entero(s);
        if (archivos.count(asa)) {
            fclose(archivos[asa]);
            archivos.erase(asa);
        }
        return true;
    }
    case 0x0A9C: {  // get_file_size h -> size
        Int32 asa = Entero(s);
        long tam = 0;
        if (archivos.count(asa)) {
            FILE *f = archivos[asa];
            long pos = ftell(f);
            fseek(f, 0, SEEK_END);
            tam = ftell(f);
            fseek(f, pos, SEEK_SET);
        }
        GuardarEntero(s, (Int32)tam);
        return true;
    }
    case 0x0A9D: {  // read_from_file h size -> var
        Int32 asa = Entero(s), tam = Entero(s);
        Int32 *var = s->GetPointerToScriptVariable(0);
        *var = 0;
        if (archivos.count(asa) && tam > 0)
            fread(var, 1, tam > 4 ? 4 : tam, archivos[asa]);
        return true;
    }
    case 0x0A9E: {  // write_to_file h size value
        Int32 asa = Entero(s), tam = Entero(s), v = Entero(s);
        if (archivos.count(asa) && tam > 0)
            fwrite(&v, 1, tam > 4 ? 4 : tam, archivos[asa]);
        return true;
    }
    case 0x0A9F:  // get_this_script_struct
        GuardarEntero(s, 0x7D000000 + (Int32)(s - CTheScripts::ScriptsArray));
        return true;
    case 0x0AA0: {  // gosub_if_false @label
        Int32 destino = Entero(s);
        if (!s->CmpFlag && s->StackDepth < MAX_STACK_DEPTH) {
            s->PCStack[s->StackDepth++] = s->PCPointer;
            s->UpdatePC(destino);
        }
        return true;
    }
    case 0x0AA1:  // return_if_false
        if (!s->CmpFlag && s->StackDepth > 0)
            s->PCPointer = s->PCStack[--s->StackDepth];
        return true;
    case 0x0AA2:  // load_dynamic_library "x.dll" -> h (no hay)
        Texto(s, t1, sizeof(t1));
        GuardarEntero(s, 0);
        s->UpdateCompareFlag(false);
        return true;
    case 0x0AA3:  // free_dynamic_library h
        Entero(s);
        return true;
    case 0x0AA4:  // get_dynamic_library_procedure "nombre" h -> addr
        Texto(s, t1, sizeof(t1));
        Entero(s);
        GuardarEntero(s, 0);
        s->UpdateCompareFlag(false);
        return true;
    case 0x0AA5:    // call_function addr nparams pop args...
    case 0x0AA6:    // call_method addr struct nparams pop args...
    case 0x0AA7:    // call_function_return addr nparams pop args... -> ret
    case 0x0AA8: {  // call_method_return addr struct nparams pop args... -> ret
        Entero(s);
        if (orden == 0x0AA6 || orden == 0x0AA8)
            Entero(s);
        Int32 n = Entero(s);
        Entero(s);
        for (Int32 i = 0; i < n; i++) {
            if (EsTexto(Tipo(s)))
                Texto(s, t1, sizeof(t1));
            else
                Entero(s);
        }
        if (orden == 0x0AA7 || orden == 0x0AA8)
            GuardarEntero(s, 0);
        static int dicho;
        if (dicho++ < 5)
            LOG("cleo: %.8s llama a una funcion del exe de PC (%04X): no hay en este motor", s->ScriptName, orden);
        return true;
    }
    case 0x0AA9:  // is_game_version_original
        s->UpdateCompareFlag(true);
        return true;
    case 0x0AAA:  // get_script_struct_named "nombre" -> ptr
        Texto(s, t1, sizeof(t1));
        GuardarEntero(s, 0);
        s->UpdateCompareFlag(false);
        return true;
    case 0x0AAB: {  // does_file_exist "ruta"
        Texto(s, t1, sizeof(t1));
        struct stat st;
        s->UpdateCompareFlag(stat(Ruta(t1).c_str(), &st) == 0);
        return true;
    }
    case 0x0AAC:  // load_audio_stream "ruta" -> h (sin flujos de audio aun)
        Texto(s, t1, sizeof(t1));
        GuardarEntero(s, 0);
        s->UpdateCompareFlag(false);
        return true;
    case 0x0AAD:  // set_audio_stream_state h state
        SaltarEnteros(s, 2);
        return true;
    case 0x0AAE:  // release_audio_stream h
        Entero(s);
        return true;
    case 0x0AAF:  // get_audio_stream_length h -> len
        Entero(s);
        GuardarEntero(s, 0);
        return true;
    case 0x0AB0: {  // is_key_pressed vk: los botones extra del mando tactil
        Int32 vk = Entero(s);
        bool abajo = vk > 0 && vk < 256 && teclas[vk] > 0;
        // la generica tambien con las de izquierda o derecha (VK_SHIFT con VK_RSHIFT...)
        if (!abajo && vk >= 0x10 && vk <= 0x12)
            abajo = teclas[0xA0 + (vk - 0x10) * 2] > 0 || teclas[0xA1 + (vk - 0x10) * 2] > 0;
        s->UpdateCompareFlag(abajo);
        return true;
    }
    case 0x0AB1: {  // cleo_call @label nparams args... (los valores de vuelta se guardan al volver, con 0AB2)
        EstadoScript *e = Estado(s);
        Int32 destino = Entero(s);
        Int32 n = Entero(s);
        Int32 args[NUM_LOCAL_VARIABLES];
        for (Int32 i = 0; i < n; i++) {
            Int32 v;
            if (EsTexto(Tipo(s))) {
                Texto(s, t1, sizeof(t1));
                v = NuevaAsa();
                textos[v] = t1;
            } else {
                v = Entero(s);
            }
            if (i < NUM_LOCAL_VARIABLES)
                args[i] = v;
        }
        if (!e) {
            *r = Terminar(s);
            return true;
        }
        Llamada ll;
        ll.retorno = s->PCPointer;
        memcpy(ll.locales, s->Locals, sizeof(ll.locales));
        e->pila.push_back(ll);
        for (Int32 i = 0; i < n && i < NUM_LOCAL_VARIABLES; i++)
            s->Locals[i] = args[i];
        s->UpdatePC(destino);
        return true;
    }
    case 0x0AB2: {  // cleo_return nret valores...
        EstadoScript *e = Estado(s);
        Int32 n = Entero(s);
        Int32 vals[NUM_SCRIPT_PARAMS];
        for (Int32 i = 0; i < n; i++) {
            Int32 v = Entero(s);
            if (i < NUM_SCRIPT_PARAMS)
                vals[i] = v;
        }
        if (!e || e->pila.empty()) {
            *r = Terminar(s);
            return true;
        }
        Llamada ll = e->pila.back();
        e->pila.pop_back();
        memcpy(s->Locals, ll.locales, sizeof(ll.locales));
        s->PCPointer = ll.retorno;
        // los valores, a las variables que siguen al 0AB1
        for (Int32 i = 0; i < n && i < NUM_SCRIPT_PARAMS; i++) {
            ScriptParams[0] = vals[i];
            s->StoreParameters(1);
        }
        return true;
    }
    case 0x0AB3: {  // set_cleo_shared_var idx value
        Int32 i = Entero(s), v = Entero(s);
        if (i >= 0 && i < (Int32)(sizeof(compartidas) / sizeof(compartidas[0])))
            compartidas[i] = v;
        return true;
    }
    case 0x0AB4: {  // get_cleo_shared_var idx -> value
        Int32 i = Entero(s);
        GuardarEntero(s, i >= 0 && i < (Int32)(sizeof(compartidas) / sizeof(compartidas[0])) ? compartidas[i] : 0);
        return true;
    }
    case 0x0AB5:  // store_actor closest_vehicle / closest_ped
        Entero(s);
        GuardarEntero(s, -1);
        GuardarEntero(s, -1);
        return true;
    case 0x0AB6:  // get_target_blip_coords -> x y z
        GuardarReal(s, 0);
        GuardarReal(s, 0);
        GuardarReal(s, 0);
        s->UpdateCompareFlag(false);
        return true;
    case 0x0ABA: {  // end_custom_thread_named "nombre"
        Texto(s, t1, sizeof(t1));
        for (CRunningScript *o = CTheScripts::pActiveScripts; o;) {
            CRunningScript *sig = o->pNext;
            if (o != s && ResaCleoEsScript(o) && strncasecmp(o->ScriptName, t1, SCRIPT_TEXT_LABEL_LENGTH) == 0)
                o->ShutdownThisScript();
            o = sig;
        }
        return true;
    }
    case 0x0AC6:  // get_label_pointer @label -> ptr
    case 0x0AC7:  // get_var_pointer var -> ptr
        Entero(s);
        GuardarEntero(s, NuevaAsa());
        return true;
    case 0x0AC8: {  // allocate_memory size -> ptr
        Entero(s);
        Int32 asa = NuevaAsa();
        textos[asa] = "";
        GuardarEntero(s, asa);
        s->UpdateCompareFlag(true);
        return true;
    }
    case 0x0AC9:  // free_allocated_memory ptr
        textos.erase(Entero(s));
        return true;
    case 0x0ACA:  // print_help_string "texto"
        Texto(s, t1, sizeof(t1));
        CHud::SetHelpMessage(Duradero(t1), false, false, false);
        return true;
    case 0x0ACB: {  // print_big_string "texto" time style
        Texto(s, t1, sizeof(t1));
        Int32 tiempo = Entero(s), estilo = Entero(s);
        CMessages::AddBigMessage((char *)Duradero(t1), tiempo, (UInt16)(estilo > 0 ? estilo - 1 : 0));
        return true;
    }
    case 0x0ACC:    // print_string "texto" time
    case 0x0ACD: {  // print_string_now "texto" time
        Texto(s, t1, sizeof(t1));
        Int32 tiempo = Entero(s);
        if (orden == 0x0ACC)
            CMessages::AddMessage((char *)Duradero(t1), tiempo, 0, false);
        else
            CMessages::AddMessageJumpQ((char *)Duradero(t1), tiempo, 0, false);
        return true;
    }
    case 0x0ACE: {  // print_help_formatted "fmt" args...
        Texto(s, t1, sizeof(t1));
        CHud::SetHelpMessage(Duradero(Formatear(s, t1)), false, false, false);
        return true;
    }
    case 0x0ACF: {  // print_big_formatted "fmt" time style args...
        Texto(s, t1, sizeof(t1));
        Int32 tiempo = Entero(s), estilo = Entero(s);
        CMessages::AddBigMessage((char *)Duradero(Formatear(s, t1)), tiempo, (UInt16)(estilo > 0 ? estilo - 1 : 0));
        return true;
    }
    case 0x0AD0:    // print_formatted "fmt" time args...
    case 0x0AD1: {  // print_formatted_now "fmt" time args...
        Texto(s, t1, sizeof(t1));
        Int32 tiempo = Entero(s);
        std::string t = Formatear(s, t1);
        if (orden == 0x0AD0)
            CMessages::AddMessage((char *)Duradero(t), tiempo, 0, false);
        else
            CMessages::AddMessageJumpQ((char *)Duradero(t), tiempo, 0, false);
        return true;
    }
    case 0x0AD2:  // get_char_player_is_targeting player -> char
        Entero(s);
        GuardarEntero(s, -1);
        s->UpdateCompareFlag(false);
        return true;
    case 0x0AD3: {  // string_format destino "fmt" args...
        UInt8 *destino = s->PCPointer;
        // el destino va antes del formato: se salta, se lee el formato y los argumentos, y se vuelve a escribirlo
        if (EsTexto(Tipo(s)))
            Texto(s, t2, sizeof(t2));
        else
            Entero(s);
        Texto(s, t1, sizeof(t1));
        std::string t = Formatear(s, t1);
        UInt8 *fin = s->PCPointer;
        s->PCPointer = destino;
        GuardarTexto(s, t.c_str());
        s->PCPointer = fin;
        return true;
    }
    case 0x0AD4:  // scan_string "texto" "fmt" vars... -> nvalores
        Texto(s, t1, sizeof(t1));
        Texto(s, t2, sizeof(t2));
        GuardarEntero(s, 0);
        SaltarHastaFin(s);
        s->UpdateCompareFlag(false);
        return true;
    case 0x0AD5: {  // file_seek h offset origin
        Int32 asa = Entero(s), off = Entero(s), origen = Entero(s);
        bool ok = archivos.count(asa) && fseek(archivos[asa], off, origen) == 0;
        s->UpdateCompareFlag(ok);
        return true;
    }
    case 0x0AD6: {  // is_end_of_file_reached h
        Int32 asa = Entero(s);
        s->UpdateCompareFlag(!archivos.count(asa) || feof(archivos[asa]));
        return true;
    }
    case 0x0AD7: {  // read_string_from_file h -> buffer size
        Int32 asa = Entero(s);
        UInt8 *destino = s->PCPointer;
        if (EsTexto(Tipo(s)))
            Texto(s, t2, sizeof(t2));
        else
            Entero(s);
        Int32 tam = Entero(s);
        UInt8 *fin = s->PCPointer;
        t1[0] = 0;
        bool ok = archivos.count(asa) && fgets(t1, tam > 0 && tam < MAX_TEXTO ? tam : MAX_TEXTO, archivos[asa]);
        s->PCPointer = destino;
        GuardarTexto(s, ok ? t1 : "");
        s->PCPointer = fin;
        s->UpdateCompareFlag(ok);
        return true;
    }
    case 0x0AD8: {  // write_string_to_file h "texto"
        Int32 asa = Entero(s);
        Texto(s, t1, sizeof(t1));
        bool ok = archivos.count(asa) && fputs(t1, archivos[asa]) >= 0;
        s->UpdateCompareFlag(ok);
        return true;
    }
    case 0x0AD9: {  // write_formatted_text_to_file h "fmt" args...
        Int32 asa = Entero(s);
        Texto(s, t1, sizeof(t1));
        std::string t = Formatear(s, t1);
        if (archivos.count(asa))
            fputs(t.c_str(), archivos[asa]);
        return true;
    }
    case 0x0ADA:  // scan_file h "fmt" vars... -> nvalores
        Entero(s);
        Texto(s, t1, sizeof(t1));
        GuardarEntero(s, 0);
        SaltarHastaFin(s);
        s->UpdateCompareFlag(false);
        return true;
    case 0x0ADB:  // get_name_of_vehicle_model model -> texto
        Entero(s);
        GuardarTexto(s, "");
        return true;
    case 0x0ADC:  // test_cheat "TEXTO"
        Texto(s, t1, sizeof(t1));
        s->UpdateCompareFlag(false);
        return true;
    case 0x0ADD:  // spawn_vehicle_by_cheating model
        Entero(s);
        return true;
    case 0x0ADE:  // get_text_label_string "CLAVE" -> texto
        Texto(s, t1, sizeof(t1));
        GuardarTexto(s, TheText.Get(t1));
        return true;
    case 0x0ADF:  // add_text_label "CLAVE" "texto"
        Texto(s, t1, sizeof(t1));
        Texto(s, t2, sizeof(t2));
        gxt[t1] = t2;
        return true;
    case 0x0AE0:  // remove_text_label "CLAVE"
        Texto(s, t1, sizeof(t1));
        gxt.erase(t1);
        return true;
    case 0x0AE1:  // find_random_char_near_point x y z radius find_next pass_deads -> char
    case 0x0AE2:  // find_random_vehicle_near_point x y z radius find_next pass_wrecked -> car
        SaltarEnteros(s, 6);
        GuardarEntero(s, -1);
        s->UpdateCompareFlag(false);
        return true;
    case 0x0AE3:  // find_random_object_near_point x y z radius find_next -> obj
        SaltarEnteros(s, 5);
        GuardarEntero(s, -1);
        s->UpdateCompareFlag(false);
        return true;
    case 0x0AE4: {  // does_directory_exist "ruta"
        Texto(s, t1, sizeof(t1));
        struct stat st;
        s->UpdateCompareFlag(stat(Ruta(t1).c_str(), &st) == 0 && S_ISDIR(st.st_mode));
        return true;
    }
    case 0x0AE5:  // create_directory "ruta"
        Texto(s, t1, sizeof(t1));
        s->UpdateCompareFlag(mkdir(Ruta(t1).c_str(), 0775) == 0 || errno == EEXIST);
        return true;
    case 0x0AE6:    // find_first_file "mascara" -> h nombre
    case 0x0AE7: {  // find_next_file h -> nombre
        Int32 asa;
        if (orden == 0x0AE6) {
            Texto(s, t1, sizeof(t1));
            std::string ruta = Ruta(t1);
            size_t barra = ruta.find_last_of('/');
            DIR *d = opendir(ruta.substr(0, barra).c_str());
            asa = d ? NuevaAsa() : 0;
            if (d) {
                busquedas[asa] = d;
                patrones[asa] = ruta.substr(barra + 1);
            }
            GuardarEntero(s, asa);
        } else {
            asa = Entero(s);
        }
        const char *hallado = NULL;
        if (busquedas.count(asa)) {
            for (struct dirent *e; (e = readdir(busquedas[asa])) != NULL;) {
                if (fnmatch(patrones[asa].c_str(), e->d_name, FNM_CASEFOLD) == 0) {
                    hallado = e->d_name;
                    break;
                }
            }
        }
        GuardarTexto(s, hallado ? hallado : "");
        s->UpdateCompareFlag(hallado != NULL);
        return true;
    }
    case 0x0AE8: {  // find_close h
        Int32 asa = Entero(s);
        if (busquedas.count(asa)) {
            closedir(busquedas[asa]);
            busquedas.erase(asa);
            patrones.erase(asa);
        }
        return true;
    }
    case 0x0AE9:  // pop_float -> f
        GuardarReal(s, 0);
        return true;
    case 0x0AED: {  // float_to_string f "fmt" -> texto
        float f = Real(s);
        Texto(s, t1, sizeof(t1));
        snprintf(t2, sizeof(t2), t1, (double)f);
        GuardarTexto(s, t2);
        return true;
    }
    case 0x0AEE: {  // exp base exponente -> r
        float b = Real(s), e = Real(s);
        GuardarReal(s, powf(b, e));
        return true;
    }
    case 0x0AEF: {  // log valor base -> r
        float v = Real(s), b = Real(s);
        GuardarReal(s, b > 0 && b != 1 ? logf(v) / logf(b) : 0);
        return true;
    }
    default: {
        static int dicho;
        if (dicho++ < 20)
            LOG("cleo: %.8s usa la orden %04X, que este motor aun no tiene: el script termina", s->ScriptName,
                (unsigned)orden);
        *r = Terminar(s);
        return true;
    }
    }
}
