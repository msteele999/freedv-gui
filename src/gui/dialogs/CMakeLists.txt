add_library(fdv_gui_dialogs STATIC
    callsign_watchlist.cpp
    begin_recording.cpp
    dlg_filter.cpp
    dlg_options.cpp
    dlg_setup_wizard.cpp
    freedv_reporter.cpp
    log_entry.cpp
    monitor_volume_adj.cpp
    tot_warning.cpp)

target_include_directories(fdv_gui_dialogs PRIVATE ${CODEC2_INCLUDE_DIRS} ${CMAKE_CURRENT_SOURCE_DIR}/../.. ${CMAKE_CURRENT_BINARY_DIR}/../..)

target_link_libraries(fdv_gui_dialogs PUBLIC FreeDVBackend::samplerate fdv_gui_controls fdv_gui_theme fdv_gui_util fdv_config fdv_audio_pipeline_extra)

target_compile_options(fdv_gui_dialogs PRIVATE ${WARNINGS_AS_ERRORS_FLAGS})

if(HAMLIB_ADD_DEPENDENCY)
add_dependencies(fdv_gui_dialogs hamlib)
endif(HAMLIB_ADD_DEPENDENCY)

if(BOOTSTRAP_WXWIDGETS)
    add_dependencies(fdv_gui_dialogs wx::core wx::base wx::aui wx::html wx::net wx::adv wx::propgrid)
    target_compile_definitions(fdv_gui_dialogs PRIVATE ${WXBUILD_BUILD_DEFS})
    target_include_directories(fdv_gui_dialogs PRIVATE ${WXBUILD_INCLUDES})
endif(BOOTSTRAP_WXWIDGETS)

if(W2MWS_PACKAGE)
    file(READ ${CMAKE_SOURCE_DIR}/docs/RELEASE_NOTES.md _release_notes)
    string(FIND "${_release_notes}" "# What's New in FreeDV W2MWS.${W2MWS_RELEASE_NUMBER}\n" _release_title)
    if(NOT _release_title EQUAL 0)
        message(FATAL_ERROR "docs/RELEASE_NOTES.md title must match the W2MWS release counter")
    endif()
    include(${CMAKE_SOURCE_DIR}/cmake/EmbedFiles.cmake)
    freedv_embed_files(${CMAKE_CURRENT_BINARY_DIR}/freedv_release_notes.h
                      FREEDV_RELEASE_NOTES ${CMAKE_SOURCE_DIR}/docs/RELEASE_NOTES.md)
    target_sources(fdv_gui_dialogs PRIVATE release_notes.cpp)
    target_include_directories(fdv_gui_dialogs PRIVATE ${CMAKE_CURRENT_BINARY_DIR})
endif()
