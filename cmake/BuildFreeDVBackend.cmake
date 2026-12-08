include(FetchContent)

FetchContent_Declare(
    freedv_backend
    GIT_REPOSITORY https://github.com/freedv/freedv-backend
    # Pin upstream v2.0-dev with the Reporter sideband API used by the GUI.
    # Keep a fixed commit for reproducible W2MWS builds.
    GIT_TAG f7a55fce6e4143f9bd11c63eaf361089c3a79cb2
    PATCH_COMMAND ${CMAKE_COMMAND} "-DBACKEND_SOURCE_DIR=<SOURCE_DIR>"
        -P "${CMAKE_CURRENT_LIST_DIR}/PinRADE.cmake"
)

FetchContent_MakeAvailable(freedv_backend)

# Backport only upstream Reporter refusal handling (29f5a987, 2f211b9).
# Keep the W2MWS backend pin, RADE/audio code, dependency versions and sideband API.
# Run on each configure so populated/disconnected source overrides are covered too.
find_package(Git REQUIRED)
# Preserve exact upstream patch context without trailing whitespace in this template.
string(ASCII 9 _refusal_patch_tab)
set(REFUSAL_PATCH_WS_0 " ")
set(REFUSAL_PATCH_WS_1 " ${_refusal_patch_tab}")
set(REFUSAL_PATCH_WS_2 "     ")
set(REFUSAL_PATCH_WS_3 "        ")
set(REFUSAL_PATCH_WS_4 "         ")
set(_reporter_refusal_patch "${CMAKE_CURRENT_BINARY_DIR}/BackendReporterRefusal.patch")
configure_file("${CMAKE_CURRENT_LIST_DIR}/BackendReporterRefusal.patch.in"
    "${_reporter_refusal_patch}" @ONLY)
unset(REFUSAL_PATCH_WS_0)
unset(REFUSAL_PATCH_WS_1)
unset(REFUSAL_PATCH_WS_2)
unset(REFUSAL_PATCH_WS_3)
unset(REFUSAL_PATCH_WS_4)
unset(_refusal_patch_tab)
execute_process(
    COMMAND "${GIT_EXECUTABLE}" apply --ignore-space-change --reverse --check "${_reporter_refusal_patch}"
    WORKING_DIRECTORY "${freedv_backend_SOURCE_DIR}"
    RESULT_VARIABLE _refusal_already_applied OUTPUT_QUIET ERROR_QUIET)
if(NOT _refusal_already_applied EQUAL 0)
    execute_process(
        COMMAND "${GIT_EXECUTABLE}" apply --ignore-space-change --check "${_reporter_refusal_patch}"
        WORKING_DIRECTORY "${freedv_backend_SOURCE_DIR}"
        RESULT_VARIABLE _refusal_patch_check OUTPUT_QUIET ERROR_VARIABLE _refusal_patch_error)
    if(NOT _refusal_patch_check EQUAL 0)
        message(FATAL_ERROR "Selected backend cannot accept the Reporter refusal backport: ${_refusal_patch_error}")
    endif()
    execute_process(
        COMMAND "${GIT_EXECUTABLE}" apply --ignore-space-change "${_reporter_refusal_patch}"
        WORKING_DIRECTORY "${freedv_backend_SOURCE_DIR}"
        RESULT_VARIABLE _refusal_patch_result OUTPUT_QUIET ERROR_VARIABLE _refusal_patch_error)
    if(NOT _refusal_patch_result EQUAL 0)
        message(FATAL_ERROR "Could not apply the Reporter refusal backport: ${_refusal_patch_error}")
    endif()
endif()
unset(_reporter_refusal_patch)
unset(_refusal_already_applied)
unset(_refusal_patch_check)
unset(_refusal_patch_result)
unset(_refusal_patch_error)

# A populated source tree can be older than GIT_TAG when FetchContent is fully
# disconnected, or when FETCHCONTENT_SOURCE_DIR_FREEDV_BACKEND overrides it.
# Check the headers actually selected, without compiling or running anything.
function(freedv_require_backend_sideband_api)
    set(reporting_dir "${freedv_backend_SOURCE_DIR}/src/reporting")
    foreach(header IReporter.h FreeDVReporter.h)
        set(source "${reporting_dir}/${header}")
        if(NOT EXISTS "${source}")
            message(FATAL_ERROR "FreeDV backend reporting header not found: ${source}")
        endif()
        set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${source}")
        file(READ "${source}" content)
        if(header STREQUAL "IReporter.h")
            set(required_api "enum class Sideband" "sidebandChange(")
        else()
            set(required_api "using SidebandChangeFn" "setOnSidebandChangeFn(" "setOnQSYRequestWithSidebandFn(" "using ReportingRefusedFn" "setReportingRefusedFn(")
        endif()
        foreach(api IN LISTS required_api)
            string(FIND "${content}" "${api}" position)
            if(position EQUAL -1)
                message(FATAL_ERROR
                    "The FreeDV backend at ${freedv_backend_SOURCE_DIR} lacks the required Reporter API (${api}). "
                    "Reconfigure with -DFETCHCONTENT_FULLY_DISCONNECTED=OFF to populate the pinned backend, "
                    "or update FETCHCONTENT_SOURCE_DIR_FREEDV_BACKEND/the prepopulated sources to a compatible revision. "
                    "A stale dependency checkout cannot be used with this GUI.")
            endif()
        endforeach()
    endforeach()
endfunction()

freedv_require_backend_sideband_api()

# PATCH_COMMAND is skipped for fully disconnected/prepopulated dependencies.
# Do not silently configure the backend's floating RADE dependency in that case.
set(_freedv_build_rade "${freedv_backend_SOURCE_DIR}/cmake/BuildRADE.cmake")
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${_freedv_build_rade}")
file(READ "${_freedv_build_rade}" _freedv_build_rade_contents)
if(NOT _freedv_build_rade_contents MATCHES "GIT_TAG 77980d6eb02f16e3f59a60243b4d7578b364b67e")
    message(FATAL_ERROR
        "The backend at ${freedv_backend_SOURCE_DIR} has not had PinRADE.cmake applied. "
        "Refresh/repopulate this dependency with FETCHCONTENT_FULLY_DISCONNECTED=OFF "
        "so its PATCH_COMMAND pins the required dual-mode RADE 2.4 revision.")
endif()
unset(_freedv_build_rade)
unset(_freedv_build_rade_contents)

# rade_BINARY_DIR is set in freedv_backend but it doesn't propagate upward
# when using FetchContent. Need to reset it here so that macOS .app generation
# works properly.
set(rade_BINARY_DIR ${freedv_backend_BINARY_DIR}/rade_build)
