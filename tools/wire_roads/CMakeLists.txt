cmake_minimum_required(VERSION 3.24)
project(wire_roads LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(WIRE_SOURCE "" CACHE PATH "Checkout of the wire repository")
if(NOT EXISTS "${WIRE_SOURCE}/domains/road/CMakeLists.txt")
  message(FATAL_ERROR "Set WIRE_SOURCE to a checkout of wire.")
endif()

function(wire_enable_msvc_target_defaults target_name)
  if(MSVC)
    target_compile_options(${target_name} PRIVATE /utf-8 /bigobj)
  endif()
endfunction()

add_subdirectory("${WIRE_SOURCE}/domains/road" road)
add_executable(export_roads export_roads.cpp)
target_link_libraries(export_roads PRIVATE road)
