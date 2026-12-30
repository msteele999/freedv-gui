#
# freedv-backend: an installed one (FREEDV_USE_SYSTEM_BACKEND), or else its
# source, built along with FreeDV (from GitHub at FREEDV_BACKEND_GIT_TAG, or
# from a local copy given with -DFETCHCONTENT_SOURCE_DIR_FREEDV_BACKEND=...).
# Either way, its libraries are the targets FreeDVBackend::fdv_util etc.
#
option(FREEDV_USE_SYSTEM_BACKEND
    "Use an installed freedv-backend (find_package(freedv-backend)) rather than building its source"
    OFF)
set(FREEDV_BACKEND_GIT_TAG "01468cc4dc58e8a07af1451ae51c0504f085f27b" CACHE STRING
    "freedv-backend branch, tag or commit to build, when not using an installed one")

if(NOT FREEDV_BACKEND_GIT_TAG STREQUAL "01468cc4dc58e8a07af1451ae51c0504f085f27b")
    message(FATAL_ERROR "W2MWS requires the approved freedv-backend commit 01468cc4dc58e8a07af1451ae51c0504f085f27b; refresh the stale cache.")
endif()

# Immutable RADE source identity, also consumed by the reference producer.
set(W2MWS_RADE_COMMIT "9d7a950dd6139d3a054a57a98aa19fae52471f6c")

# Set when the backend built here also built librade (rather than using an
# installed one): its build directory, for finding and installing it.
set(rade_BINARY_DIR "")

if(FREEDV_USE_SYSTEM_BACKEND)
    message(FATAL_ERROR "W2MWS V1 text requires the verified source-built backend EOO hook. Installed backend headers/binaries cannot prove this ABI; use the approved source build.")
else()
    if(FREEDV_SYSTEM_DEPS)
        message(FATAL_ERROR "This compatibility profile requires verified bundled backend/RADE sources; system dependency mode has no approved EOO-hook provenance yet.")
    endif()

    # Built here, the backend's libraries are static and end up inside FreeDV.
    # Shared ones would only exist in the build tree (they're never installed
    # from here), so an installed FreeDV couldn't start: a shared backend
    # belongs in its own package, used with FREEDV_USE_SYSTEM_BACKEND.
    if(FREEDV_BACKEND_SHARED)
        message(FATAL_ERROR
            "This verified W2MWS compatibility profile requires a source-built static backend; "
            "shared/installed backend hook provenance is not approved.")
    endif()

    include(FetchContent)
    find_package(Git REQUIRED)
    set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS
        "${CMAKE_CURRENT_LIST_DIR}/BackendV1EooCallback.patch"
        "${CMAKE_CURRENT_LIST_DIR}/ApplyBackendV1EooCallback.cmake")
    FetchContent_Declare(
        freedv_backend
        GIT_REPOSITORY https://github.com/freedv/freedv-backend
        GIT_TAG ${FREEDV_BACKEND_GIT_TAG}
    )
    # Populate first so verification/patching precedes backend configuration.
    # This explicit flow also supports the project's CMake 3.16 minimum.
    FetchContent_GetProperties(freedv_backend)
    if(NOT freedv_backend_POPULATED)
        cmake_policy(PUSH)
        if(POLICY CMP0169)
            cmake_policy(SET CMP0169 OLD)
        endif()
        FetchContent_Populate(freedv_backend)
        cmake_policy(POP)
    endif()
    execute_process(COMMAND "${CMAKE_COMMAND}"
        "-DSOURCE_DIR=${freedv_backend_SOURCE_DIR}"
        "-DPATCH_FILE=${CMAKE_CURRENT_LIST_DIR}/BackendV1EooCallback.patch"
        "-DPROVENANCE_FILE=${CMAKE_BINARY_DIR}/w2mws-backend-provenance.txt"
        -P "${CMAKE_CURRENT_LIST_DIR}/ApplyBackendV1EooCallback.cmake"
        RESULT_VARIABLE _patch_result)
    if(NOT _patch_result EQUAL 0)
        message(FATAL_ERROR "Approved backend EOO hook verification failed.")
    endif()
    if(FREEDV_BACKEND_USE_SYSTEM_RADE OR RADE_C_SOURCE_DIR OR RADE_C_BINARY_DIR)
        message(FATAL_ERROR "Use the approved RADE source population; unverified installed/prebuilt RADE is not accepted.")
    endif()
    # Use the backend's supported source override to avoid its mutable tag.
    # GitHub release archives omit the WAV fixtures through export-ignore.
    FetchContent_Declare(w2mws_rade
        GIT_REPOSITORY https://github.com/freedv/rade_c
        GIT_TAG ${W2MWS_RADE_COMMIT}
        GIT_SUBMODULES "")
    FetchContent_GetProperties(w2mws_rade)
    if(NOT w2mws_rade_POPULATED)
        cmake_policy(PUSH)
        if(POLICY CMP0169)
            cmake_policy(SET CMP0169 OLD)
        endif()
        FetchContent_Populate(w2mws_rade)
        cmake_policy(POP)
    endif()
    if(NOT IS_DIRECTORY "${w2mws_rade_SOURCE_DIR}/.git")
        message(FATAL_ERROR "RADE source override must be a standalone Git checkout, not an archive or linked worktree.")
    endif()
    execute_process(COMMAND "${GIT_EXECUTABLE}" -C "${w2mws_rade_SOURCE_DIR}" rev-parse HEAD
        OUTPUT_VARIABLE _rade_head OUTPUT_STRIP_TRAILING_WHITESPACE RESULT_VARIABLE _rade_head_result)
    execute_process(COMMAND "${GIT_EXECUTABLE}" -C "${w2mws_rade_SOURCE_DIR}" status --porcelain --untracked-files=all
        OUTPUT_VARIABLE _rade_dirty OUTPUT_STRIP_TRAILING_WHITESPACE RESULT_VARIABLE _rade_status_result)
    if(NOT _rade_head_result EQUAL 0 OR NOT _rade_head STREQUAL W2MWS_RADE_COMMIT OR
       NOT _rade_status_result EQUAL 0 OR NOT _rade_dirty STREQUAL "")
        message(FATAL_ERROR "RADE population is stale or modified; use the approved clean immutable checkout.")
    endif()
    if(NOT EXISTS "${w2mws_rade_SOURCE_DIR}/wav/all.wav")
        message(FATAL_ERROR "RADE checkout lacks required speech fixtures; archive exports are not supported.")
    endif()
    if((RADE_C_URL AND NOT RADE_C_URL STREQUAL w2mws_rade_SOURCE_DIR) OR RADE_C_URL_HASH)
        message(FATAL_ERROR "Stale RADE source override; use a fresh build with the verified Git source population.")
    endif()
    # ExternalProject copies this verified directory, including its Git identity,
    # into the backend's existing rade_src layout before configuring/building it.
    set(RADE_C_URL "${w2mws_rade_SOURCE_DIR}" CACHE STRING "Verified immutable W2MWS RADE source" FORCE)
    set(RADE_C_URL_HASH "" CACHE STRING "Git source override; identity verified above" FORCE)
    file(APPEND "${CMAKE_BINARY_DIR}/w2mws-backend-provenance.txt"
        "rade_commit=${W2MWS_RADE_COMMIT}\nrade_source=${RADE_C_URL}\nrade_input=verified-git-directory\n")
    add_subdirectory("${freedv_backend_SOURCE_DIR}" "${freedv_backend_BINARY_DIR}")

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
            set(_expected "set(RADE_C_GIT_TAG v2.0.0)")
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
            set(required_api "using SidebandChangeFn" "setOnSidebandChangeFn(" "setOnQSYRequestWithSidebandFn("
                "using ReportingRefusedFn" "setReportingRefusedFn("
                "using TxUpdateWithContainingModeFn" "setOnTransmitUpdateWithContainingModeFn(")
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
