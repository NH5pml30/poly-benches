cmake_minimum_required(VERSION 3.20)
project(polybench_ppc C)

option(POLYBENCH_PPC_LLVM "Use the ppchibicc LLVM backend" OFF)

# ppchibicc accepts GCC-style depfiles but has no CMake compiler module.
if(NOT CMAKE_DEPFILE_FLAGS_C)
    set(CMAKE_DEPFILE_FLAGS_C "-MD -MT <DEP_TARGET> -MF <DEP_FILE>")
endif()

# The PPC extension parser currently asserts in C23 mode; use GNU C17.
set(CMAKE_C_STANDARD 17)
set(CMAKE_C_STANDARD_REQUIRED ON)
set(CMAKE_C_EXTENSIONS ON)
set(CMAKE_RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/bin")

file(GLOB BENCHES RELATIVE "${CMAKE_CURRENT_SOURCE_DIR}/src" CONFIGURE_DEPENDS
    "${CMAKE_CURRENT_SOURCE_DIR}/src/*/")
foreach(bench IN LISTS BENCHES)
    file(GLOB SOURCES CONFIGURE_DEPENDS "${CMAKE_CURRENT_SOURCE_DIR}/src/${bench}/*.ppc")
    if(SOURCES)
        set_source_files_properties(${SOURCES} PROPERTIES LANGUAGE C)
        add_executable(${bench} ${SOURCES})
        target_compile_options(${bench} PRIVATE -xc)
        if(POLYBENCH_PPC_LLVM)
            set(llvm_options --backend=llvm -O3)
            target_compile_options(${bench} PRIVATE ${llvm_options})
            target_link_options(${bench} PRIVATE ${llvm_options})
        endif()
        target_include_directories(${bench} PRIVATE
            "${CMAKE_CURRENT_SOURCE_DIR}/../common"
            "${CMAKE_CURRENT_SOURCE_DIR}/src/${bench}")
    endif()
endforeach()
