# reSA: sustituto de FindPkgConfig para el CMake de sa_modern en Android. No hay pkg-config: las dependencias ya estan
# resueltas por native/sa/CMakeLists.txt (PkgConfig::<PREFIJO> y <PREFIJO>_FOUND). pkg_check_modules no toca las que
# ya existen (el CMake de sa_modern llama a algunas, como glesv2, sin mirar PKG_CONFIG_FOUND, y la real las pondria a
# falso) y deja sin encontrar las demas (Vulkan, FFmpeg, shaderc...).
set(PKG_CONFIG_FOUND FALSE)
set(PkgConfig_FOUND FALSE)
macro(pkg_check_modules prefijo)
  if(NOT TARGET PkgConfig::${prefijo})
    set(${prefijo}_FOUND FALSE)
  endif()
endmacro()
