# Unified W2MWS identity. Keep the release counter in the root CMakeLists.txt.
# Product and package identities remain independent of the selected RADE mode.
set(FREEDV_DISPLAY_VERSION "${FreeDV_VERSION}")
if(FREEDV_VERSION_TAG)
    string(APPEND FREEDV_DISPLAY_VERSION "-${FREEDV_VERSION_TAG}")
endif()
string(APPEND FREEDV_DISPLAY_VERSION "-W2MWS.${W2MWS_RELEASE_NUMBER}")
set(FREEDV_RELEASE_TAG "v${FREEDV_DISPLAY_VERSION}")
