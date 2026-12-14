# The *_fast environments (framework = arduino, espidf): the example's sources.
# The libraries still come from lib_deps, which PlatformIO builds itself.
file(GLOB_RECURSE app_sources
     "${CMAKE_CURRENT_LIST_DIR}/*.c" "${CMAKE_CURRENT_LIST_DIR}/*.cpp")
idf_component_register(SRCS ${app_sources} INCLUDE_DIRS "." "../include")
