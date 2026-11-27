cmake_minimum_required(VERSION 3.20)
project(polybench_ppc C)

# The PPC extension parser currently asserts in C23 mode; use GNU C17.
set(CMAKE_C_STANDARD 17)
set(CMAKE_C_STANDARD_REQUIRED ON)
set(CMAKE_RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/bin")

file(GLOB BENCHES RELATIVE "${CMAKE_CURRENT_SOURCE_DIR}/src" CONFIGURE_DEPENDS
    "${CMAKE_CURRENT_SOURCE_DIR}/src/*/")
foreach(bench IN LISTS BENCHES)
    file(GLOB SOURCES CONFIGURE_DEPENDS "${CMAKE_CURRENT_SOURCE_DIR}/src/${bench}/*.ppc")
    if(SOURCES)
        set_source_files_properties(${SOURCES} PROPERTIES LANGUAGE C)
        add_executable(${bench} ${SOURCES})
        target_compile_options(${bench} PRIVATE -xc)
        target_include_directories(${bench} PRIVATE
            "${CMAKE_CURRENT_SOURCE_DIR}/../common")
    endif()
endforeach()
