cmake_minimum_required(VERSION 3.22.1)

project("noteweave_native")

# Declare a shared native library using the JNI source bridge.
add_library(
        noteweave_native
        SHARED
        native-lib.cpp
)

# Link platform log libraries.
find_library(
        log-lib
        log
)

target_link_libraries(
        noteweave_native
        ${log-lib}
)
