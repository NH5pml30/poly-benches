cmake_minimum_required(VERSION 3.20)
project(polybench_cpp CXX)

set(CMAKE_CXX_STANDARD 23)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/bin")

file(GLOB BENCHES RELATIVE "${CMAKE_CURRENT_SOURCE_DIR}/src" CONFIGURE_DEPENDS
    "${CMAKE_CURRENT_SOURCE_DIR}/src/*/")
foreach(bench IN LISTS BENCHES)
    file(GLOB SOURCES CONFIGURE_DEPENDS "${CMAKE_CURRENT_SOURCE_DIR}/src/${bench}/*.cpp")
    if(SOURCES)
        add_executable(${bench} ${SOURCES})
        target_include_directories(${bench} PRIVATE
            "${CMAKE_CURRENT_SOURCE_DIR}/../common")
    endif()
endforeach()
