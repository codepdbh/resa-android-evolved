// reSA Android Evolved: un modloader con la estructura de carpetas del ModLoader de PC (de LINK/2012), sobre el motor
// de sa_modern. El de PC es un .asi de Windows y no puede funcionar aqui: este hace lo esencial con los mismos mods.
//
// <datos>/modloader/<mod>/... (subcarpetas a cualquier profundidad). Cada archivo vale por su nombre, este donde este:
//   - modelos y lo que va en los .img (.dff .txd .col .ifp .rrr .scm, los .ipl de streaming y los nodes*.dat), y las
//     entradas de los .img que traiga el mod: van a un .img propio (modloader/.resa/modloader.img) que CStreaming
//     registra antes que gta3.img (parche en CStreaming::InitImageList); como gana la primera entrada de cada nombre,
//     sustituyen a las del juego sin tocar sus archivos;
//   - los archivos sueltos (handling.cfg, .ide, .ipl, .dat, .gxt, hud.txd, fonts.txd...): al abrir el juego un
//     archivo de su carpeta con ese nombre, se abre el del mod (parche en gtasa_fopen, platform/win32.cpp);
//   - los scripts CLEO (.cs, .csa) arrancan con los de la carpeta cleo (cleo.cpp).
// Si dos mods traen el mismo archivo gana el de la carpeta que va antes por orden alfabetico. Las carpetas que empiezan
// por punto o guion bajo se ignoran (para desactivar un mod sin borrarlo). El .img propio solo se rehace si cambian
// los archivos (modloader/.resa/firma.txt). Lo que se ha cargado, a logs/modloader.txt (lo ensena MenuMods.java).
#include <dirent.h>
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/stat.h>

#include <algorithm>
#include <map>
#include <set>
#include <string>
#include <vector>

// la cabecera del port cambia fopen por gtasa_fopen, que pregunta aqui (resa_modloader_sustituto): este archivo lee y
// escribe rutas reales
#undef fopen
#undef mkdir

extern "C" const char *resa_carpeta_datos();

namespace {

const uint32_t SECTOR = 2048;
const size_t NOMBRE_IMG = 24;  // CDirectory::DirectoryInfo::name

struct Archivo
{
    std::string ruta;    // completa
    std::string nombre;  // en minusculas
    std::string mod;     // la carpeta de primer nivel
};

struct EntradaImg
{
    std::string nombre;  // como va en el .img (el original, hasta 23 letras)
    std::string origen;  // el archivo del que sale
    uint64_t desde;      // dentro de origen
    uint64_t largo;
    std::string mod;
};

struct InfoMod
{
    int modelos, datos, scripts;
};

pthread_once_t preparado = PTHREAD_ONCE_INIT;
std::map<std::string, std::string> sueltos;  // nombre en minusculas -> ruta del mod
std::vector<std::string> scripts;
std::map<std::string, InfoMod> infoMods;
std::string imagen;  // relativa a la carpeta del juego, para AddImageToList; vacia si no hay

std::string Minusculas(std::string t)
{
    for (size_t i = 0; i < t.size(); i++)
        t[i] = (char)tolower((unsigned char)t[i]);
    return t;
}

std::string Extension(const std::string &nombre)
{
    size_t p = nombre.find_last_of('.');
    return p == std::string::npos ? "" : nombre.substr(p + 1);
}

std::string Carpeta()
{
    return std::string(resa_carpeta_datos()) + "/modloader";
}

bool AntesSinMayusculas(const std::string &a, const std::string &b)
{
    return strcasecmp(a.c_str(), b.c_str()) < 0;
}

void Recorrer(const std::string &dir, const std::string &mod, std::vector<Archivo> *salida)
{
    DIR *d = opendir(dir.c_str());
    if (!d)
        return;
    std::vector<std::string> nombres;
    for (struct dirent *e; (e = readdir(d)) != NULL;) {
        if (e->d_name[0] == '.' || (mod.empty() && e->d_name[0] == '_'))
            continue;
        nombres.push_back(e->d_name);
    }
    closedir(d);
    std::sort(nombres.begin(), nombres.end(), AntesSinMayusculas);
    for (size_t i = 0; i < nombres.size(); i++) {
        std::string ruta = dir + "/" + nombres[i];
        struct stat st;
        if (stat(ruta.c_str(), &st) != 0)
            continue;
        if (S_ISDIR(st.st_mode)) {
            Recorrer(ruta, mod.empty() ? nombres[i] : mod, salida);
        } else if (S_ISREG(st.st_mode) && !mod.empty()) {
            Archivo a;
            a.ruta = ruta;
            a.nombre = Minusculas(nombres[i]);
            a.mod = mod;
            salida->push_back(a);
        }
    }
}

bool VaEnImg(const std::string &nombre)
{
    std::string ext = Extension(nombre);
    if (ext == "dff" || ext == "txd" || ext == "col" || ext == "ifp" || ext == "rrr" || ext == "scm")
        return true;
    if (ext == "ipl")
        return nombre.find("_stream") != std::string::npos;
    if (ext == "dat")
        return nombre.compare(0, 5, "nodes") == 0;
    return false;
}

bool EsSuelto(const std::string &nombre)
{
    static const char *exts[] = {"dat", "cfg", "ide", "ipl", "txd", "dff", "col", "ifp", "fxp", "gxt", "zon", "grp",
                                 "ped"};
    std::string ext = Extension(nombre);
    for (size_t i = 0; i < sizeof(exts) / sizeof(exts[0]); i++)
        if (ext == exts[i])
            return true;
    return false;
}

// las entradas de un .img (VER2) que trae un mod
void LeerImg(const Archivo &a, std::vector<EntradaImg> *entradas)
{
    FILE *f = fopen(a.ruta.c_str(), "rb");
    if (!f)
        return;
    char tag[4];
    uint32_t n = 0;
    if (fread(tag, 1, 4, f) == 4 && memcmp(tag, "VER2", 4) == 0 && fread(&n, 4, 1, f) == 1 && n < 100000) {
        for (uint32_t i = 0; i < n; i++) {
            unsigned char e[32];
            if (fread(e, 1, 32, f) != 32)
                break;
            uint32_t posn;
            uint16_t tam, real;
            memcpy(&posn, e, 4);
            memcpy(&tam, e + 4, 2);
            memcpy(&real, e + 6, 2);
            char nombre[NOMBRE_IMG + 1];
            memcpy(nombre, e + 8, NOMBRE_IMG);
            nombre[NOMBRE_IMG] = 0;
            EntradaImg en;
            en.nombre = nombre;
            en.origen = a.ruta;
            en.desde = (uint64_t)posn * SECTOR;
            en.largo = (uint64_t)(real ? real : tam) * SECTOR;
            en.mod = a.mod;
            entradas->push_back(en);
        }
    } else {
        fprintf(stderr, "modloader: %s no es un .img de SA (VER2)\n", a.ruta.c_str());
    }
    fclose(f);
}

bool Copiar(FILE *destino, const std::string &origen, uint64_t desde, uint64_t largo)
{
    FILE *f = fopen(origen.c_str(), "rb");
    if (!f)
        return false;
    fseeko(f, (off_t)desde, SEEK_SET);
    static char buf[65536];
    uint64_t queda = largo;
    while (queda > 0) {
        size_t n = fread(buf, 1, queda < sizeof(buf) ? (size_t)queda : sizeof(buf), f);
        if (n == 0)
            break;
        fwrite(buf, 1, n, destino);
        queda -= n;
    }
    fclose(f);
    // lo que falte (un .img que miente en su tamano), con ceros
    static const char ceros[4096] = {0};
    while (queda > 0) {
        size_t n = queda < sizeof(ceros) ? (size_t)queda : sizeof(ceros);
        fwrite(ceros, 1, n, destino);
        queda -= n;
    }
    return true;
}

// escribe modloader/.resa/modloader.img con las entradas; false si no se pudo
bool EscribirImg(const std::string &ruta, const std::vector<EntradaImg> &entradas)
{
    FILE *f = fopen((ruta + ".tmp").c_str(), "wb");
    if (!f)
        return false;
    uint32_t n = (uint32_t)entradas.size();
    uint32_t cabecera = 8 + 32 * n;
    uint32_t sector = (cabecera + SECTOR - 1) / SECTOR;
    fwrite("VER2", 1, 4, f);
    fwrite(&n, 4, 1, f);
    std::vector<uint32_t> sectores(n);
    for (uint32_t i = 0; i < n; i++) {
        uint32_t s = (uint32_t)((entradas[i].largo + SECTOR - 1) / SECTOR);
        if (s == 0)
            s = 1;
        sectores[i] = s;
        unsigned char e[32];
        memset(e, 0, sizeof(e));
        uint16_t tam = (uint16_t)s;
        memcpy(e, &sector, 4);
        memcpy(e + 4, &tam, 2);
        strncpy((char *)e + 8, entradas[i].nombre.c_str(), NOMBRE_IMG - 1);
        fwrite(e, 1, 32, f);
        sector += s;
    }
    static const char ceros[SECTOR] = {0};
    fwrite(ceros, 1, ((cabecera + SECTOR - 1) / SECTOR) * SECTOR - cabecera, f);
    for (uint32_t i = 0; i < n; i++) {
        Copiar(f, entradas[i].origen, entradas[i].desde, entradas[i].largo);
        uint64_t relleno = (uint64_t)sectores[i] * SECTOR - entradas[i].largo;
        fwrite(ceros, 1, (size_t)relleno, f);
    }
    bool ok = ferror(f) == 0;
    ok = fclose(f) == 0 && ok;
    if (ok)
        ok = rename((ruta + ".tmp").c_str(), ruta.c_str()) == 0;
    if (!ok)
        remove((ruta + ".tmp").c_str());
    return ok;
}

std::string LeerTexto(const std::string &ruta)
{
    std::string t;
    FILE *f = fopen(ruta.c_str(), "rb");
    if (!f)
        return t;
    char buf[4096];
    size_t n;
    while ((n = fread(buf, 1, sizeof(buf), f)) > 0)
        t.append(buf, n);
    fclose(f);
    return t;
}

void EscribirTexto(const std::string &ruta, const std::string &t)
{
    FILE *f = fopen(ruta.c_str(), "wb");
    if (f) {
        fwrite(t.data(), 1, t.size(), f);
        fclose(f);
    }
}

void Preparar()
{
    std::string carpeta = Carpeta();
    std::string logs = std::string(resa_carpeta_datos()) + "/logs/modloader.txt";
    struct stat st;
    if (stat(carpeta.c_str(), &st) != 0 || !S_ISDIR(st.st_mode)) {
        remove(logs.c_str());
        return;
    }
    std::vector<Archivo> archivos;
    Recorrer(carpeta, "", &archivos);

    std::vector<EntradaImg> entradas;
    std::set<std::string> enImg;  // nombres (minusculas) ya puestos: gana el primero
    std::vector<Archivo> imgs;
    for (size_t i = 0; i < archivos.size(); i++) {
        const Archivo &a = archivos[i];
        InfoMod &info = infoMods[a.mod];
        std::string ext = Extension(a.nombre);
        if (ext == "cs" || ext == "csa") {
            scripts.push_back(a.ruta);
            info.scripts++;
            continue;
        }
        if (ext == "img") {
            imgs.push_back(a);
            continue;
        }
        bool usado = false;
        if (VaEnImg(a.nombre)) {
            if (a.nombre.size() >= NOMBRE_IMG) {
                fprintf(stderr, "modloader: %s: nombre de mas de %d letras, no cabe en un .img\n", a.ruta.c_str(),
                        (int)NOMBRE_IMG - 1);
            } else if (enImg.insert(a.nombre).second) {
                EntradaImg en;
                en.nombre = a.ruta.substr(a.ruta.find_last_of('/') + 1);
                en.origen = a.ruta;
                en.desde = 0;
                stat(a.ruta.c_str(), &st);
                en.largo = (uint64_t)st.st_size;
                en.mod = a.mod;
                entradas.push_back(en);
                usado = true;
            }
        }
        if (EsSuelto(a.nombre) && !sueltos.count(a.nombre)) {
            sueltos[a.nombre] = a.ruta;
            usado = true;
        }
        if (usado) {
            if (VaEnImg(a.nombre))
                info.modelos++;
            else
                info.datos++;
        }
    }
    // las entradas de los .img de los mods, despues de los archivos sueltos (estos ganan)
    for (size_t i = 0; i < imgs.size(); i++) {
        std::vector<EntradaImg> desdeImg;
        LeerImg(imgs[i], &desdeImg);
        for (size_t k = 0; k < desdeImg.size(); k++) {
            if (enImg.insert(Minusculas(desdeImg[k].nombre)).second) {
                entradas.push_back(desdeImg[k]);
                infoMods[desdeImg[k].mod].modelos++;
            }
        }
    }

    // el .img propio, rehecho solo si cambio algo
    if (!entradas.empty()) {
        std::string resa = carpeta + "/.resa";
        mkdir(resa.c_str(), 0775);
        std::string ruta = resa + "/modloader.img";
        std::string firma;
        for (size_t i = 0; i < entradas.size(); i++) {
            stat(entradas[i].origen.c_str(), &st);
            char linea[1200];
            snprintf(linea, sizeof(linea), "%s|%s|%llu|%llu|%lld|%lld\n", entradas[i].nombre.c_str(),
                     entradas[i].origen.c_str(), (unsigned long long)entradas[i].desde,
                     (unsigned long long)entradas[i].largo, (long long)st.st_size, (long long)st.st_mtime);
            firma += linea;
        }
        bool vale = stat(ruta.c_str(), &st) == 0 && LeerTexto(resa + "/firma.txt") == firma;
        if (!vale) {
            fprintf(stderr, "modloader: preparando %d archivos en modloader/.resa/modloader.img\n",
                    (int)entradas.size());
            vale = EscribirImg(ruta, entradas);
            EscribirTexto(resa + "/firma.txt", vale ? firma : "");
        }
        if (vale)
            imagen = "modloader\\.resa\\modloader.img";
        else
            fprintf(stderr, "modloader: no se pudo escribir %s\n", ruta.c_str());
    }

    std::string texto;
    for (std::map<std::string, InfoMod>::iterator m = infoMods.begin(); m != infoMods.end(); ++m) {
        char linea[600];
        snprintf(linea, sizeof(linea), "%s\t%d\t%d\t%d\n", m->first.c_str(), m->second.modelos, m->second.datos,
                 m->second.scripts);
        texto += linea;
    }
    EscribirTexto(logs, texto);
    fprintf(stderr, "modloader: %d mods, %d entradas de .img, %d archivos sueltos, %d scripts\n", (int)infoMods.size(),
            (int)entradas.size(), (int)sueltos.size(), (int)scripts.size());
}

void Asegurar()
{
    pthread_once(&preparado, Preparar);
}

}  // namespace

// gtasa_fopen (platform/win32.cpp), para leer: el archivo del mod que sustituye a ese, o NULL
extern "C" const char *resa_modloader_sustituto(const char *ruta)
{
    Asegurar();
    if (sueltos.empty() || !ruta)
        return NULL;
    // ni los propios archivos de modloader ni los de la carpeta de usuario (partidas, ajustes)
    if (strstr(ruta, "/modloader/") || strncasecmp(ruta, "modloader/", 10) == 0 || strstr(ruta, "/Usuario/"))
        return NULL;
    const char *barra = strrchr(ruta, '/');
    const char *barraW = strrchr(ruta, '\\');
    if (barraW > barra)
        barra = barraW;
    std::map<std::string, std::string>::iterator s = sueltos.find(Minusculas(barra ? barra + 1 : ruta));
    if (s == sueltos.end())
        return NULL;
    static int dichos;
    if (dichos++ < 200)
        fprintf(stderr, "modloader: %s -> %s\n", ruta, s->second.c_str());
    return s->second.c_str();
}

// CStreaming::InitImageList: el .img de los mods, para registrarlo antes que gta3.img; NULL si no hay
extern "C" const char *resa_modloader_imagen()
{
    Asegurar();
    return imagen.empty() ? NULL : imagen.c_str();
}

// cleo.cpp: los scripts CLEO de los mods
void ResaModloaderScripts(std::vector<std::string> *salida)
{
    Asegurar();
    salida->insert(salida->end(), scripts.begin(), scripts.end());
}
