cmake_minimum_required(VERSION 3.20)
# Select the default before project() loads the vcpkg toolchain, so Release
# dependencies are preferred even with a multi-config Visual Studio generator.
if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release CACHE STRING "Build configuration")
endif()
# Prefer Boost's package configuration on modern CMake (FindBoost was removed).
if(POLICY CMP0167)
  cmake_policy(SET CMP0167 NEW)
endif()
project(gvd_uav LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# CGAL >= 5.x is header-only; it brings GMP/MPFR (or Boost.Multiprecision).
find_package(CGAL REQUIRED)
# Use modern Python discovery; avoid removed FindPythonInterp/FindPythonLibs.
set(PYBIND11_FINDPYTHON ON)
find_package(Python 3.9 COMPONENTS Interpreter Development.Module REQUIRED)
find_package(pybind11 CONFIG REQUIRED)

pybind11_add_module(_gvd_engine
  cpp/bindings.cpp
  cpp/polygon_convexity.cpp
  cpp/polygon_partition.cpp
  cpp/generalized_voronoi_engine.cpp)
target_include_directories(_gvd_engine PRIVATE cpp)
target_link_libraries(_gvd_engine PRIVATE CGAL::CGAL)
if(MSVC)
  target_compile_options(_gvd_engine PRIVATE /bigobj /O2 /EHsc)
endif()

install(TARGETS _gvd_engine DESTINATION gvd_uav)
