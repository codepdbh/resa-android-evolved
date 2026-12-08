// reSA Android Evolved: el audio de CLEO (las ordenes 0AAC-0AC5 del plugin de audio de CLEO 4).
//
// En PC el plugin usa BASS; aqui cada flujo es una fuente de OpenAL Soft (la del juego, con su contexto) con el
// archivo entero decodificado: mp3 (minimp3, CC0), ogg (vorbisfile, el del juego) y wav. Los 3D son mono y se colocan
// cada fotograma respecto a la camara (fuente relativa al oyente, que el juego deja en el origen), siguiendo a su
// objeto, personaje o coche. Se pausan con el juego y suenan al volumen de efectos del menu.
#include "Core/Camera.h"
#include "Core/Pools.h"
#include "Vehicles/Heli.h"  // en 32 bits la reserva de vehiculos mide su hueco con CHeli
#include "Core/Timer.h"
#include "FrontEnd/Frontend.h"
#include "Objects/CutsceneObject.h"
#include "Objects/Object.h"
#include "Peds/Ped.h"
#include "Peds/copped.h"
#include "Vehicles/Vehicle.h"
#include "cleo_interno.h"

#include <AL/al.h>
#include <AL/alc.h>
#include <vorbis/vorbisfile.h>

#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <strings.h>

#include <map>
#include <vector>

#define MINIMP3_IMPLEMENTATION
#include "terceros/minimp3/minimp3_ex.h"

using namespace cleo;

namespace {

enum Sigue { NADA, COORDENADAS, OBJETO, PERSONAJE, COCHE };

struct Flujo
{
    ALuint fuente;
    ALuint buffer;
    bool tresD;
    float volumen;
    float duracion;  // segundos
    bool pausadoPorJuego;
    Sigue sigue;
    Int32 entidad;
    CVector posicion;
};

std::map<Int32, Flujo> flujos;
Int32 siguienteAsa = 0x7C000001;

// ---- decodificar: el archivo entero a PCM de 16 bits ----

bool Mp3(const std::string &ruta, std::vector<int16_t> *pcm, int *canales, int *frecuencia)
{
    mp3dec_t dec;
    mp3dec_file_info_t info;
    memset(&info, 0, sizeof(info));
    if (mp3dec_load(&dec, ruta.c_str(), &info, NULL, NULL) != 0 || !info.buffer || info.samples == 0) {
        free(info.buffer);
        return false;
    }
    pcm->assign(info.buffer, info.buffer + info.samples);
    *canales = info.channels;
    *frecuencia = info.hz;
    free(info.buffer);
    return true;
}

bool Ogg(const std::string &ruta, std::vector<int16_t> *pcm, int *canales, int *frecuencia)
{
    OggVorbis_File vf;
    if (ov_fopen(ruta.c_str(), &vf) != 0)
        return false;
    vorbis_info *vi = ov_info(&vf, -1);
    *canales = vi ? vi->channels : 0;
    *frecuencia = vi ? (int)vi->rate : 0;
    char buf[16384];
    int seccion;
    for (;;) {
        long n = ov_read(&vf, buf, sizeof(buf), 0, 2, 1, &seccion);
        if (n <= 0)
            break;
        const int16_t *m = (const int16_t *)buf;
        pcm->insert(pcm->end(), m, m + n / 2);
    }
    ov_clear(&vf);
    return *canales > 0 && !pcm->empty();
}

bool Wav(const std::string &ruta, std::vector<int16_t> *pcm, int *canales, int *frecuencia)
{
    FILE *f = fopen(ruta.c_str(), "rb");
    if (!f)
        return false;
    char riff[12];
    bool ok = false;
    int bits = 0;
    if (fread(riff, 1, 12, f) == 12 && memcmp(riff, "RIFF", 4) == 0 && memcmp(riff + 8, "WAVE", 4) == 0) {
        char cab[8];
        while (fread(cab, 1, 8, f) == 8) {
            uint32_t tam;
            memcpy(&tam, cab + 4, 4);
            if (memcmp(cab, "fmt ", 4) == 0) {
                unsigned char fmt[16];
                if (tam < 16 || fread(fmt, 1, 16, f) != 16)
                    break;
                uint16_t formato = fmt[0] | fmt[1] << 8;
                *canales = fmt[2] | fmt[3] << 8;
                *frecuencia = fmt[4] | fmt[5] << 8 | fmt[6] << 16 | fmt[7] << 24;
                bits = fmt[14] | fmt[15] << 8;
                if (formato != 1)  // solo PCM
                    break;
                fseek(f, (long)tam - 16 + (tam & 1), SEEK_CUR);
            } else if (memcmp(cab, "data", 4) == 0 && bits) {
                std::vector<unsigned char> datos(tam);
                size_t leido = fread(&datos[0], 1, tam, f);
                if (bits == 16) {
                    pcm->resize(leido / 2);
                    memcpy(&(*pcm)[0], &datos[0], pcm->size() * 2);
                } else if (bits == 8) {
                    pcm->resize(leido);
                    for (size_t i = 0; i < leido; i++)
                        (*pcm)[i] = (int16_t)((datos[i] - 128) << 8);
                }
                ok = !pcm->empty();
                break;
            } else {
                fseek(f, (long)tam + (tam & 1), SEEK_CUR);
            }
        }
    }
    fclose(f);
    return ok;
}

bool Decodificar(const std::string &ruta, bool mono, std::vector<int16_t> *pcm, int *canales, int *frecuencia)
{
    const char *ext = strrchr(ruta.c_str(), '.');
    bool ok;
    if (ext && strcasecmp(ext, ".ogg") == 0)
        ok = Ogg(ruta, pcm, canales, frecuencia);
    else if (ext && strcasecmp(ext, ".wav") == 0)
        ok = Wav(ruta, pcm, canales, frecuencia);
    else
        ok = Mp3(ruta, pcm, canales, frecuencia) || Ogg(ruta, pcm, canales, frecuencia);
    if (!ok || *canales < 1 || *frecuencia <= 0)
        return false;
    // OpenAL solo coloca en 3D las fuentes mono; y no hay formatos de mas de 2 canales sin extensiones
    if ((mono && *canales > 1) || *canales > 2) {
        int c = *canales;
        size_t n = pcm->size() / c;
        for (size_t i = 0; i < n; i++) {
            int suma = 0;
            for (int k = 0; k < c; k++)
                suma += (*pcm)[i * c + k];
            (*pcm)[i] = (int16_t)(suma / c);
        }
        pcm->resize(n);
        *canales = 1;
    }
    return true;
}

// ---- los flujos ----

float VolumenEfectos()
{
    return FrontEndMenuManager.m_PrefsSfxVolume / 64.0f;
}

Int32 Cargar(const char *nombre, bool tresD)
{
    if (!alcGetCurrentContext())
        return 0;
    std::string ruta = Ruta(nombre);
    std::vector<int16_t> pcm;
    int canales = 0, frecuencia = 0;
    if (!Decodificar(ruta, tresD, &pcm, &canales, &frecuencia)) {
        Log("cleo: no se pudo cargar el audio %s", ruta.c_str());
        return 0;
    }
    Flujo f;
    memset(&f, 0, sizeof(f));
    alGetError();
    alGenBuffers(1, &f.buffer);
    alBufferData(f.buffer, canales == 1 ? AL_FORMAT_MONO16 : AL_FORMAT_STEREO16, &pcm[0],
                 (ALsizei)(pcm.size() * sizeof(int16_t)), frecuencia);
    alGenSources(1, &f.fuente);
    alSourcei(f.fuente, AL_BUFFER, (ALint)f.buffer);
    alSourcei(f.fuente, AL_SOURCE_RELATIVE, AL_TRUE);
    alSource3f(f.fuente, AL_POSITION, 0.0f, 0.0f, 0.0f);
    if (tresD) {
        alSourcef(f.fuente, AL_REFERENCE_DISTANCE, 5.0f);
        alSourcef(f.fuente, AL_MAX_DISTANCE, 150.0f);
        alSourcef(f.fuente, AL_ROLLOFF_FACTOR, 1.0f);
    }
    if (alGetError() != AL_NO_ERROR) {
        alDeleteSources(1, &f.fuente);
        alDeleteBuffers(1, &f.buffer);
        return 0;
    }
    f.tresD = tresD;
    f.volumen = 1.0f;
    f.duracion = (float)(pcm.size() / canales) / frecuencia;
    f.sigue = NADA;
    alSourcef(f.fuente, AL_GAIN, f.volumen * VolumenEfectos());
    Int32 asa = siguienteAsa++;
    flujos[asa] = f;
    return asa;
}

void Quitar(Int32 asa)
{
    std::map<Int32, Flujo>::iterator i = flujos.find(asa);
    if (i == flujos.end())
        return;
    alSourceStop(i->second.fuente);
    alDeleteSources(1, &i->second.fuente);
    alDeleteBuffers(1, &i->second.buffer);
    flujos.erase(i);
}

Flujo *Buscar(Int32 asa)
{
    std::map<Int32, Flujo>::iterator i = flujos.find(asa);
    return i != flujos.end() ? &i->second : NULL;
}

// donde esta lo que sigue un flujo 3D; false si ya no existe
bool PosicionDe(Flujo &f, CVector *p)
{
    CEntity *e = NULL;
    switch (f.sigue) {
    case NADA:
        return false;
    case COORDENADAS:
        *p = f.posicion;
        return true;
    case OBJETO:
        e = CPools::GetObjectPool().GetAt(f.entidad);
        break;
    case PERSONAJE:
        e = CPools::GetPedPool().GetAt(f.entidad);
        break;
    case COCHE:
        e = CPools::GetVehiclePool().GetAt(f.entidad);
        break;
    }
    if (!e)
        return false;
    *p = e->GetPosition();
    f.posicion = *p;
    return true;
}

}  // namespace

void CleoAudioFotograma()
{
    if (flujos.empty() || !alcGetCurrentContext())
        return;
    bool pausado = TIMER_PAUSED;
    float volumen = VolumenEfectos();
    CCam &cam = TheCamera.Cams[TheCamera.ActiveCam];
    CVector delante = cam.Front, arriba = cam.Up;
    CVector derecha = CrossProduct(delante, arriba);
    for (std::map<Int32, Flujo>::iterator i = flujos.begin(); i != flujos.end(); ++i) {
        Flujo &f = i->second;
        ALint estado;
        alGetSourcei(f.fuente, AL_SOURCE_STATE, &estado);
        if (pausado && estado == AL_PLAYING) {
            alSourcePause(f.fuente);
            f.pausadoPorJuego = true;
        } else if (!pausado && f.pausadoPorJuego) {
            f.pausadoPorJuego = false;
            alSourcePlay(f.fuente);
        }
        alSourcef(f.fuente, AL_GAIN, f.volumen * volumen);
        CVector p;
        if (f.tresD && PosicionDe(f, &p)) {
            // a coordenadas de la camara: x a la derecha, y arriba, -z delante (lo que OpenAL espera del oyente)
            CVector d = p - cam.Source;
            alSource3f(f.fuente, AL_POSITION, DotProduct(d, derecha), DotProduct(d, arriba), -DotProduct(d, delante));
        }
    }
}

void CleoAudioReiniciar()
{
    while (!flujos.empty())
        Quitar(flujos.begin()->first);
}

bool CleoAudio(CRunningScript *s, Int32 orden, Int8 *)
{
    char t1[MAX_TEXTO];
    switch (orden) {
    case 0x0AAC:    // load_audio_stream "ruta" -> h
    case 0x0AC1: {  // load_3d_audio_stream "ruta" -> h
        Texto(s, t1, sizeof(t1));
        Int32 asa = Cargar(t1, orden == 0x0AC1);
        GuardarEntero(s, asa);
        s->UpdateCompareFlag(asa != 0);
        return true;
    }
    case 0x0AAD: {  // set_audio_stream_state h accion (0 parar, 1 reproducir, 2 pausar, 3 seguir)
        Flujo *f = Buscar(Entero(s));
        Int32 accion = Entero(s);
        if (f) {
            f->pausadoPorJuego = false;
            if (accion == 0)
                alSourceStop(f->fuente);
            else if (accion == 1) {
                alSourceRewind(f->fuente);
                alSourcePlay(f->fuente);
            } else if (accion == 2)
                alSourcePause(f->fuente);
            else if (accion == 3)
                alSourcePlay(f->fuente);
        }
        return true;
    }
    case 0x0AAE:  // remove_audio_stream h
        Quitar(Entero(s));
        return true;
    case 0x0AAF: {  // get_audio_stream_length h -> segundos
        Flujo *f = Buscar(Entero(s));
        GuardarEntero(s, f ? (Int32)f->duracion : 0);
        return true;
    }
    case 0x0AB9: {  // get_audio_stream_state h -> -1 parado, 1 sonando, 2 en pausa
        Flujo *f = Buscar(Entero(s));
        Int32 estado = -1;
        if (f) {
            ALint e;
            alGetSourcei(f->fuente, AL_SOURCE_STATE, &e);
            estado = e == AL_PLAYING || f->pausadoPorJuego ? 1 : e == AL_PAUSED ? 2 : -1;
        }
        GuardarEntero(s, estado);
        return true;
    }
    case 0x0ABB: {  // get_audio_stream_volume h -> v
        Flujo *f = Buscar(Entero(s));
        GuardarReal(s, f ? f->volumen : 0.0f);
        return true;
    }
    case 0x0ABC: {  // set_audio_stream_volume h v
        Flujo *f = Buscar(Entero(s));
        float v = Real(s);
        if (f) {
            f->volumen = v < 0.0f ? 0.0f : v;
            alSourcef(f->fuente, AL_GAIN, f->volumen * VolumenEfectos());
        }
        return true;
    }
    case 0x0AC0: {  // set_audio_stream_looped h bool
        Flujo *f = Buscar(Entero(s));
        Int32 bucle = Entero(s);
        if (f)
            alSourcei(f->fuente, AL_LOOPING, bucle ? AL_TRUE : AL_FALSE);
        return true;
    }
    case 0x0AC2: {  // set_play_3d_audio_stream_at_coords h x y z
        Flujo *f = Buscar(Entero(s));
        float x = Real(s), y = Real(s), z = Real(s);
        if (f) {
            f->sigue = COORDENADAS;
            f->posicion = CVector(x, y, z);
        }
        return true;
    }
    case 0x0AC3:    // set_play_3d_audio_stream_at_object h obj
    case 0x0AC4:    // ..._at_char h char
    case 0x0AC5: {  // ..._at_car h car
        Flujo *f = Buscar(Entero(s));
        Int32 entidad = Entero(s);
        if (f) {
            f->sigue = orden == 0x0AC3 ? OBJETO : orden == 0x0AC4 ? PERSONAJE : COCHE;
            f->entidad = entidad;
            CVector p;
            PosicionDe(*f, &p);
        }
        return true;
    }
    }
    return false;
}
