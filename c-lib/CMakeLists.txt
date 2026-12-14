cmake_minimum_required(VERSION 3.16)

project(obsbot_cli LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 11)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

set(OBSBOT_SDK_ROOT
    "${CMAKE_CURRENT_LIST_DIR}/third_party/obsbot-sdk"
    CACHE PATH "Path to OBSBOT libdev SDK root")

set(SDK_INCLUDE_PATH "${OBSBOT_SDK_ROOT}/include")

if (APPLE)
    if (CMAKE_OSX_ARCHITECTURES STREQUAL "arm64")
        set(SDK_LIB_PATH "${OBSBOT_SDK_ROOT}/macos/arm64-release")
    else ()
        set(SDK_LIB_PATH "${OBSBOT_SDK_ROOT}/macos/x86_64-release")
    endif ()
elseif (UNIX)
    if (CMAKE_SYSTEM_PROCESSOR MATCHES "x86_64|AMD64")
        set(SDK_LIB_PATH "${OBSBOT_SDK_ROOT}/lib/linux/x86_64")
    elseif (CMAKE_SYSTEM_PROCESSOR MATCHES "arm64|aarch64")
        set(SDK_LIB_PATH "${OBSBOT_SDK_ROOT}/lib/linux/arm64")
    else ()
        message(FATAL_ERROR "Unsupported architecture: ${CMAKE_SYSTEM_PROCESSOR}")
    endif ()
else ()
    message(FATAL_ERROR "This project targets Linux/macOS only.")
endif ()

add_library(obsbot-cli SHARED
    src/main.cpp
)

target_include_directories(obsbot-cli PRIVATE
    "${SDK_INCLUDE_PATH}"
)

target_link_directories(obsbot-cli PRIVATE "${SDK_LIB_PATH}")
target_link_libraries(obsbot-cli PRIVATE dev)

# Prefer loading libdev.so from the same directory as the binary.
set_target_properties(obsbot-cli PROPERTIES
    BUILD_RPATH "$ORIGIN"
    INSTALL_RPATH "$ORIGIN"
)

