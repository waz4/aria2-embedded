# Only for the *_fast environments (framework = arduino, espidf), which compile
# ESP-IDF with idf/sdkconfig.fast's network settings. The plain environments
# (framework = arduino) do not read this file.
cmake_minimum_required(VERSION 3.16.0)
set(SDKCONFIG_DEFAULTS
    "${CMAKE_CURRENT_LIST_DIR}/idf/sdkconfig.arduino"
    "${CMAKE_CURRENT_LIST_DIR}/idf/sdkconfig.fast")
# An environment can add one more (board_build.cmake_extra_args), to try a setting.
if(A2E_SDKCONFIG_EXTRA)
  list(APPEND SDKCONFIG_DEFAULTS "${CMAKE_CURRENT_LIST_DIR}/idf/${A2E_SDKCONFIG_EXTRA}")
endif()
include($ENV{IDF_PATH}/tools/cmake/project.cmake)
project(serial)

# esp-modbus (which Arduino requires; this example does not use it) adds -Werror
# of its own, and this toolchain warns in it.
idf_component_get_property(modbus_lib espressif__esp-modbus COMPONENT_LIB)
target_compile_options(${modbus_lib} PRIVATE -Wno-error=stringop-truncation)
