#
# freedv-backend: an installed one (FREEDV_USE_SYSTEM_BACKEND), or else its
# source, built along with FreeDV (from GitHub at FREEDV_BACKEND_GIT_TAG, or
# from a local copy given with -DFETCHCONTENT_SOURCE_DIR_FREEDV_BACKEND=...).
# Either way, its libraries are the targets FreeDVBackend::fdv_util etc.
#
option(FREEDV_USE_SYSTEM_BACKEND
    "Use an installed freedv-backend (find_package(freedv-backend)) rather than building its source"
    OFF)
set(FREEDV_BACKEND_GIT_TAG "b574f82b62d8e09a4213b9e83ee65ccc76b2b273" CACHE STRING
    "freedv-backend branch, tag or commit to build, when not using an installed one")

if(NOT FREEDV_BACKEND_GIT_TAG STREQUAL "b574f82b62d8e09a4213b9e83ee65ccc76b2b273")
    message(FATAL_ERROR "W2MWS requires the approved freedv-backend commit b574f82b62d8e09a4213b9e83ee65ccc76b2b273; refresh the stale cache.")
endif()

# Set when the backend built here also built librade (rather than using an
# installed one): its build directory, for finding and installing it.
set(rade_BINARY_DIR "")

if(FREEDV_USE_SYSTEM_BACKEND)
    find_package(freedv-backend 2 CONFIG REQUIRED)
    message(STATUS "Using installed freedv-backend ${freedv-backend_VERSION} (${freedv-backend_DIR})")
else()
    if(FREEDV_SYSTEM_DEPS)
        # Nothing may be downloaded: the source must be here already, and the
        # backend must use installed libraries too.
        if(NOT FETCHCONTENT_SOURCE_DIR_FREEDV_BACKEND)
            message(FATAL_ERROR
                "FREEDV_SYSTEM_DEPS is set, so freedv-backend can't be downloaded: "
                "use an installed one (-DFREEDV_USE_SYSTEM_BACKEND=ON) or give its source "
                "with -DFETCHCONTENT_SOURCE_DIR_FREEDV_BACKEND=/path/to/freedv-backend.")
        endif()
        set(FREEDV_BACKEND_SYSTEM_DEPS ON)
    endif()

    # Built here, the backend's libraries are static and end up inside FreeDV.
    # Shared ones would only exist in the build tree (they're never installed
    # from here), so an installed FreeDV couldn't start: a shared backend
    # belongs in its own package, used with FREEDV_USE_SYSTEM_BACKEND.
    if(FREEDV_BACKEND_SHARED)
        message(FATAL_ERROR
            "FREEDV_BACKEND_SHARED is only supported for a separately installed freedv-backend: "
            "build and install it on its own, then use -DFREEDV_USE_SYSTEM_BACKEND=ON.")
    endif()

    include(FetchContent)
    FetchContent_Declare(
        freedv_backend
        GIT_REPOSITORY https://github.com/freedv/freedv-backend
        GIT_TAG ${FREEDV_BACKEND_GIT_TAG}
    )
    FetchContent_MakeAvailable(freedv_backend)

    find_package(Git REQUIRED)
    execute_process(COMMAND "${GIT_EXECUTABLE}" -C "${freedv_backend_SOURCE_DIR}" rev-parse HEAD
        OUTPUT_VARIABLE _backend_head OUTPUT_STRIP_TRAILING_WHITESPACE
        RESULT_VARIABLE _backend_head_result ERROR_QUIET)
    if(NOT _backend_head_result EQUAL 0 OR NOT _backend_head STREQUAL FREEDV_BACKEND_GIT_TAG)
        message(FATAL_ERROR "Selected backend source does not match the approved W2MWS pin; repopulate the dependency or select the approved checkout.")
    endif()
    foreach(_dependency RADE RNNoise)
        set(_recipe "${freedv_backend_SOURCE_DIR}/cmake/Build${_dependency}.cmake")
        set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${_recipe}")
        file(READ "${_recipe}" _recipe_text)
        if(_dependency STREQUAL "RADE")
            set(_expected "set(RADE_C_GIT_TAG 28d4483acf7e4926a198b55d4efe1727d1b8dec5)")
        else()
            set(_expected "set(RNNOISE_GIT_TAG fc853c0d8520e7d27d3c4347cd599eb4cc0f4387)")
        endif()
        string(FIND "${_recipe_text}" "${_expected}" _position)
        if(_position EQUAL -1)
            message(FATAL_ERROR "Selected backend does not declare the approved ${_dependency} pin")
        endif()
    endforeach()

    # rade::rade is librade, whether the backend built it or found an
    # installed one; it built it if it's in its build directory.
    get_target_property(_rade_location rade::rade IMPORTED_LOCATION)
    string(FIND "${_rade_location}" "${freedv_backend_BINARY_DIR}/" _rade_in_build)
    if(_rade_in_build EQUAL 0)
        set(rade_BINARY_DIR ${freedv_backend_BINARY_DIR}/rade_build)
    endif()
endif()

# A librade built here is a shared library in the build tree, so it has to be
# installed along with FreeDV for an installed FreeDV to start. (Windows and
# macOS packaging bundle it themselves.)
if(rade_BINARY_DIR AND UNIX AND NOT APPLE)
    include(GNUInstallDirs)
    install(DIRECTORY ${rade_BINARY_DIR}/src/
        DESTINATION ${CMAKE_INSTALL_LIBDIR}
        FILES_MATCHING PATTERN "librade.so*")
    set(FREEDV_INSTALL_RPATH "$ORIGIN/../${CMAKE_INSTALL_LIBDIR}")
endif()

# The approved backend supplies Reporter refusal handling natively. Do not
# reapply the obsolete refusal backport, but keep actual-header API checks.
function(freedv_require_backend_sideband_api)
    if(FREEDV_USE_SYSTEM_BACKEND)
        get_target_property(_reporting_includes FreeDVBackend::fdv_reporting INTERFACE_INCLUDE_DIRECTORIES)
        find_path(FREEDV_BACKEND_REPORTING_INCLUDE_DIR IReporter.h HINTS ${_reporting_includes} NO_DEFAULT_PATH)
        set(reporting_dir "${FREEDV_BACKEND_REPORTING_INCLUDE_DIR}")
    else()
        set(reporting_dir "${freedv_backend_SOURCE_DIR}/src/reporting")
    endif()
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

# These backend APIs are required by the merged GUI even with a populated or
# installed backend; private Opus headers are deliberately no longer accepted.
if(FREEDV_USE_SYSTEM_BACKEND)
    get_target_property(_pipeline_includes FreeDVBackend::fdv_audio_pipeline INTERFACE_INCLUDE_DIRECTORIES)
    find_path(FREEDV_BACKEND_PIPELINE_INCLUDE_DIR RADETransmitStep.h HINTS ${_pipeline_includes} NO_DEFAULT_PATH)
    set(_pipeline_dir "${FREEDV_BACKEND_PIPELINE_INCLUDE_DIR}")
else()
    set(_pipeline_dir "${freedv_backend_SOURCE_DIR}/src/pipeline")
endif()
foreach(_header RADETransmitStep.h RADEReceiveStep.h)
    set(_source "${_pipeline_dir}/${_header}")
    if(NOT EXISTS "${_source}")
        message(FATAL_ERROR "Required backend pipeline header not found: ${_source}")
    endif()
    set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${_source}")
    file(READ "${_source}" _content)
    if(_header STREQUAL "RADETransmitStep.h")
        set(_apis "rade_speech_enc" "EooLengthInSamples(")
    else()
        set(_apis "rade_speech_dec")
    endif()
    foreach(_api IN LISTS _apis)
        string(FIND "${_content}" "${_api}" _position)
        if(_position EQUAL -1)
            message(FATAL_ERROR "Selected backend lacks required pipeline API ${_api}: ${_source}")
        endif()
    endforeach()
endforeach()
