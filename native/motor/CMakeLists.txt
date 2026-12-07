# reSA Android Evolved: build del motor (engine/resa, rama android-port) para Android ARM64.
#
# El motor no se publica: este archivo solo enumera sus fuentes desde la copia local. Se configura con
# tools/motor_android.py, que pasa el NDK, las cabeceras de terceros y la carpeta del motor.
#
# Por ahora genera una biblioteca estatica (resa_motor); la biblioteca compartida para el APK llegara con la
# capa de plataforma (Activity Java + EGL, sin SDL3) y el driver GLES3 de RenderWare.
cmake_minimum_required(VERSION 3.22)
project(ResaMotorAndroid LANGUAGES C CXX)

if(NOT ANDROID)
    message(FATAL_ERROR "Este build es solo para Android (usar el toolchain del NDK)")
endif()

set(RESA_MOTOR "" CACHE PATH "Carpeta engine/resa/source")
set(RESA_INCLUDES "" CACHE STRING "Carpetas de cabeceras (lista CMake)")
if(NOT EXISTS "${RESA_MOTOR}/StdInc.h")
    message(FATAL_ERROR "RESA_MOTOR no apunta a engine/resa/source: '${RESA_MOTOR}'")
endif()

set(CMAKE_CXX_STANDARD 23)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)

file(GLOB_RECURSE FUENTES LIST_DIRECTORIES false RELATIVE "${RESA_MOTOR}" "${RESA_MOTOR}/*.cpp")

# Fuera del build de Android: se sustituyen (ventana, D3D9, DirectInput, CRT del exe, Windows Media) o son solo de
# Windows / del ejecutable original. Ver docs/ARM64_PORT.md, seccion 8.
set(EXCLUIDOS
    "^game_sa/DatosExe/Imagen/"          # imagen de datos del exe (solo el independiente de Windows)
    "^game_sa/DatosExe/Verif"            # verificacion contra el exe en memoria
    "^port/tests/"                       # pruebas: ejecutables propios
    "^app/platform/win/"                 # ventana, D3D9, DirectInput, WinMain
    "^dllmain\\.cpp$"                    # punto de entrada del ASI
    "^PluginBase\\.cpp$"
    "^game_sa/Crt/"                      # CRT del exe (en Android, el CRT del sistema y port/ExeCrtPortable)
    "^game_sa/ExeProtectionStub\\.cpp$"
    "^game_sa/Audio/OpenAL/"             # el audio va por port/audio
    "^game_sa/Audio/Loaders/MfPcmReader\\.cpp$"
    "^game_sa/Audio/Loaders/AEWMADecoder\\.cpp$"
    "^oswrapper/oswrapper_win\\.cpp$"
    "^toolsmenu/"                        # menu de depuracion ImGui (D3D9)
    "^reversiblehooks/"                  # parches del exe en memoria: en Android las macros RH_ solo registran GuestCode
    "^app/platform/SDLWrapper\\.cpp$"    # SDL3 sobre la ventana Win32; Android tiene su propia capa (Java + EGL)
    "^libs/imgui/"                       # ImGui (bindings SDL3/DX9, stdlib): solo el menu de depuracion de Windows
)
foreach(rx IN LISTS EXCLUIDOS)
    list(FILTER FUENTES EXCLUDE REGEX "${rx}")
endforeach()
# De app/platform/win solo entra la lista de modos de video (RenderWare puro); el resto lo sustituye app/platform/android.
list(APPEND FUENTES "app/platform/win/VideoMode.cpp")
# y el driver de camara de RenderWare para D3D9 (_rwD3D9CameraClear/_rwD3D9CameraBeginUpdate), con el modo ventana de NOTSA:
# la "ventana" es la superficie EGL (port/win32_ventana.h). Solo este archivo lleva NOTSA_WINDOWED_MODE.
list(APPEND FUENTES "app/platform/win/WindowedMode.cpp")
set_source_files_properties("${RESA_MOTOR}/app/platform/win/WindowedMode.cpp" PROPERTIES COMPILE_DEFINITIONS NOTSA_WINDOWED_MODE)
list(TRANSFORM FUENTES PREPEND "${RESA_MOTOR}/")

add_library(resa_motor STATIC ${FUENTES})
target_include_directories(resa_motor PRIVATE ${RESA_INCLUDES})
target_compile_definitions(resa_motor PRIVATE
    NOTSA_PORT_ANDROID=1
    FIX_BUGS SA_SKINNED_PEDS SPDLOG_USE_STD_FORMAT SPDLOG_COMPILED_LIB
    GTASA_WITH_ZLIB_LIBPNG=1 GTASA_WITH_LIBJPEG=1 PNG_USER_MEM_SUPPORTED PNG_NO_PROGRESSIVE_READ PNG_NO_STDIO
    PNG_NO_READ_iTXt PNG_NO_WRITE_iTXt PNG_NO_WRITE_tIME
    NOTSA_SIN_CONTROL_ACCESO   # campos privados con offsetof (port/CampoX86.h), junto con -fno-access-control
    USE_DSOUND                 # audio: interfaz DirectSound sobre port/audio
)
target_compile_options(resa_motor PRIVATE
    -fms-extensions
    "SHELL:-Xclang -fno-access-control"
    -ferror-limit=25
    -w                         # por ahora sin avisos: el objetivo es que todo compile
    -fPIC
)

# ---- terceros ----
# zlib 1.1.3, libpng 1.0.12 y libjpeg 6b: las copias del motor (engine/resa/libs), las mismas versiones que el exe.
set(RESA_LIBS "${RESA_MOTOR}/../libs")
add_subdirectory("${RESA_LIBS}/zlib-1.1.3" zlib113)
add_subdirectory("${RESA_LIBS}/libpng-1.0.12" libpng1012)
add_subdirectory("${RESA_LIBS}/libjpeg-6b" libjpeg6b)
# /FI de MSVC -> -include de clang (pngwutil.c fuerza una cabecera que vuelve publicas dos funciones `static`)
set_source_files_properties("${RESA_LIBS}/libpng-1.0.12/pngwutil.c" DIRECTORY "${RESA_LIBS}/libpng-1.0.12"
    PROPERTIES COMPILE_OPTIONS "-include;${RESA_LIBS}/libpng-1.0.12/exe_funciones_estaticas.h")
foreach(t zlib113 libpng1012 libjpeg6b)
    target_compile_options(${t} PRIVATE -w -fPIC)
endforeach()

# ogg, vorbis y spdlog: las fuentes que Conan ya descargo para el build de Windows (no se publican).
set(RESA_CONAN "$ENV{USERPROFILE}/.conan2/p" CACHE PATH "Cache de paquetes de Conan 2")
file(GLOB OGG_DIR LIST_DIRECTORIES true "${RESA_CONAN}/ogg*/s/src")
file(GLOB VORBIS_DIR LIST_DIRECTORIES true "${RESA_CONAN}/vorbi*/s/src")
file(GLOB SPDLOG_DIR LIST_DIRECTORIES true "${RESA_CONAN}/spdlo*/s/src")
file(GLOB OGG_INC LIST_DIRECTORIES true "${RESA_CONAN}/b/ogg*/p/include")
file(GLOB SPDLOG_INC LIST_DIRECTORIES true "${RESA_CONAN}/b/spdlo*/p/include")
foreach(v OGG_DIR VORBIS_DIR SPDLOG_DIR OGG_INC SPDLOG_INC)
    list(LENGTH ${v} n)
    if(NOT n EQUAL 1)
        message(FATAL_ERROR "No se encuentra ${v} en ${RESA_CONAN}: '${${v}}'")
    endif()
endforeach()

add_library(ogg_android STATIC "${OGG_DIR}/src/bitwise.c" "${OGG_DIR}/src/framing.c")
target_include_directories(ogg_android PUBLIC "${OGG_INC}")

file(GLOB VORBIS_FUENTES "${VORBIS_DIR}/lib/*.c")
list(FILTER VORBIS_FUENTES EXCLUDE REGEX "/(barkmel|psytune|tone)[.]c$")
add_library(vorbis_android STATIC ${VORBIS_FUENTES})
target_include_directories(vorbis_android PUBLIC "${VORBIS_DIR}/include" PRIVATE "${VORBIS_DIR}/lib")
target_link_libraries(vorbis_android PUBLIC ogg_android)

add_library(spdlog_android STATIC
    "${SPDLOG_DIR}/src/spdlog.cpp" "${SPDLOG_DIR}/src/async.cpp" "${SPDLOG_DIR}/src/cfg.cpp"
    "${SPDLOG_DIR}/src/color_sinks.cpp" "${SPDLOG_DIR}/src/file_sinks.cpp" "${SPDLOG_DIR}/src/stdout_sinks.cpp")
target_include_directories(spdlog_android PUBLIC "${SPDLOG_INC}")
target_compile_definitions(spdlog_android PUBLIC SPDLOG_COMPILED_LIB SPDLOG_USE_STD_FORMAT)

foreach(t ogg_android vorbis_android spdlog_android)
    target_compile_options(${t} PRIVATE -w -fPIC)
endforeach()

# libjpeg-turbo (API de libjpeg 8): la que usa el plugin JPegCompress del motor (JCS_EXT_RGBA). Su CMake no admite
# add_subdirectory (usa CMAKE_SOURCE_DIR), asi que se configura aparte con el mismo toolchain.
file(GLOB TURBO_DIR LIST_DIRECTORIES true "${RESA_CONAN}/libjp*/s/src")
list(LENGTH TURBO_DIR n)
if(NOT n EQUAL 1)
    message(FATAL_ERROR "No se encuentra libjpeg-turbo en ${RESA_CONAN}: '${TURBO_DIR}'")
endif()
include(ExternalProject)
set(TURBO_BIN "${CMAKE_BINARY_DIR}/libjpeg-turbo")
ExternalProject_Add(turbo_externo
    SOURCE_DIR "${TURBO_DIR}"
    BINARY_DIR "${TURBO_BIN}"
    CMAKE_GENERATOR "Ninja"
    CMAKE_ARGS
        "-DCMAKE_TOOLCHAIN_FILE=${CMAKE_TOOLCHAIN_FILE}"
        "-DCMAKE_MAKE_PROGRAM=${CMAKE_MAKE_PROGRAM}"
        "-DANDROID_ABI=${ANDROID_ABI}"
        "-DANDROID_PLATFORM=${ANDROID_PLATFORM}"
        -DCMAKE_BUILD_TYPE=Release
        -DCMAKE_POSITION_INDEPENDENT_CODE=ON
        -DENABLE_SHARED=OFF -DENABLE_STATIC=ON
        -DWITH_JPEG8=ON -DWITH_TURBOJPEG=OFF -DWITH_TOOLS=OFF -DWITH_TESTS=OFF
    BUILD_COMMAND "${CMAKE_COMMAND}" --build "${TURBO_BIN}" --target jpeg-static
    INSTALL_COMMAND ""
    BUILD_BYPRODUCTS "${TURBO_BIN}/libjpeg.a"
)
add_library(jpeg_turbo STATIC IMPORTED)
set_target_properties(jpeg_turbo PROPERTIES IMPORTED_LOCATION "${TURBO_BIN}/libjpeg.a")
add_dependencies(jpeg_turbo turbo_externo)

# Constructores completos (C1) de clases abstractas: el motor los llama a mano (`this->CEvent::CEvent()`, extension de
# MSVC) y clang solo emite el constructor base (C2). Sin bases virtuales los dos son el mismo codigo.
set(CONSTRUCTORES_C1
    _ZN6CEventC1Ev
    _ZN21CEventAcquaintancePedC1EP4CPed9eTaskType
    _ZN22CEventEditableResponseC1E9eTaskType
    _ZN19CEventVehicleDamageC1EP8CVehicleP7CEntity11eWeaponType
    _ZN15CTaskSimpleGoToC1E10eMoveStateRK7CVectorf
    _ZN18CTaskComplexWanderC1E10eMoveStatehbf
    _ZN19CTaskComplexPartnerC1EPKcP4CPedbfba7CVector
    _ZN20CTaskComplexEnterCarC1EP8CVehiclebbbb
    _ZN19CAEStreamingDecoderC1EP13CAEDataStream
    _ZN15CAEAudioChannelC1EP12IDirectSoundtjt
)
set(DEFSYM_C1 "")
foreach(c1 IN LISTS CONSTRUCTORES_C1)
    string(REPLACE "C1E" "C2E" c2 "${c1}")
    list(APPEND DEFSYM_C1 "-Wl,--defsym=${c1}=${c2}")
endforeach()

# libresa.so: el motor entero, con la capa de plataforma (port/android, app/platform/android) y el driver GLES3.
add_library(resa SHARED "${CMAKE_CURRENT_LIST_DIR}/resa_so.cpp")
target_link_libraries(resa PRIVATE
    -Wl,--whole-archive resa_motor -Wl,--no-whole-archive
    libpng1012 zlib113 libjpeg6b jpeg_turbo vorbis_android ogg_android spdlog_android
    GLESv3 EGL android log aaudio
)
target_link_options(resa PRIVATE
    -Wl,-z,max-page-size=16384      # paginas de 16 KB (Android 15+)
    -Wl,--no-undefined              # que el enlace diga todo lo que falta
    -Wl,--error-limit=0
    -static-libstdc++
    ${DEFSYM_C1}
)
