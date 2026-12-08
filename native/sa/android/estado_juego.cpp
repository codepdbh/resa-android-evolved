// reSA Android Evolved: lo que el mando tactil necesita saber del juego para elegir su disposicion (a pie, armado, en
// coche, en moto...). Codigo del juego (C++98, con las cabeceras de sa_modern); se lee desde el hilo de la interfaz de
// Android sin cerrojos: es solo para pintar botones, un fotograma de retraso no importa.
#include "Core/player.h"
#include "Peds/PlayerPed.h"
#include "Vehicles/Vehicle.h"
#include "ModelInfo/VehicleModelInfo.h"
#include "FrontEnd/Frontend.h"
#include "Animation/CutsceneMgr.h"
#include "Weapons/WeaponInfo.h"

// Los valores que lee MandoTactil.java (CONTEXTO_*)
enum {
    CONTEXTO_NINGUNO = 0,  // menu, carga: sin botones (el menu se toca como raton)
    CONTEXTO_A_PIE,
    CONTEXTO_COMBATE,
    CONTEXTO_COCHE,
    CONTEXTO_MOTO,
    CONTEXTO_BICI,
    CONTEXTO_BARCO,
    CONTEXTO_HELICOPTERO,
    CONTEXTO_AVION,
    CONTEXTO_TREN,
    CONTEXTO_CINEMATICA,
};

extern "C" int resa_contexto_juego()
{
    if (FrontEndMenuManager.m_field5c || FrontEndMenuManager.m_MainMenu)
        return CONTEXTO_NINGUNO;
    if (CCutsceneMgr::IsCutsceneRunning())
        return CONTEXTO_CINEMATICA;
    CPlayerPed *ped = FindPlayerPed();
    if (!ped)
        return CONTEXTO_NINGUNO;
    CVehicle *vehiculo = ped->m_nPedFlags.bInVehicle ? ped->m_pMyVehicle : NULL;
    if (vehiculo) {
        switch (vehiculo->GetVehicleType()) {
        case VEHICLE_TYPE_BIKE: return CONTEXTO_MOTO;
        case VEHICLE_TYPE_BMX: return CONTEXTO_BICI;
        case VEHICLE_TYPE_BOAT: return CONTEXTO_BARCO;
        case VEHICLE_TYPE_HELI: return CONTEXTO_HELICOPTERO;
        case VEHICLE_TYPE_PLANE: return CONTEXTO_AVION;
        case VEHICLE_TYPE_TRAIN: return CONTEXTO_TREN;
        default: return CONTEXTO_COCHE;
        }
    }
    return ped->GetWeapon()->m_eWeaponType != WEAPONTYPE_UNARMED ? CONTEXTO_COMBATE : CONTEXTO_A_PIE;
}

// El idioma del juego (LANGUAGE: 0 ingles, 1 frances, 2 aleman, 3 italiano, 4 espanol), para los textos del mando
extern "C" int resa_idioma_juego()
{
    return FrontEndMenuManager.m_PrefsLanguage;
}
