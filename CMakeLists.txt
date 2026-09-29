cmake_minimum_required(VERSION 3.20)
project(gvd_uav LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release)
endif()

# CGAL >= 5.x is header-only; it brings GMP/MPFR (or Boost.Multiprecision).
find_package(CGAL REQUIRED)
find_package(pybind11 CONFIG REQUIRED)

pybind11_add_module(_gvd_engine
  cpp/bindings.cpp
  cpp/generalized_voronoi_engine.cpp)
target_include_directories(_gvd_engine PRIVATE cpp)
target_link_libraries(_gvd_engine PRIVATE CGAL::CGAL)
if(MSVC)
  target_compile_options(_gvd_engine PRIVATE /bigobj /O2 /EHsc)
endif()

install(TARGETS _gvd_engine DESTINATION gvd_uav)
