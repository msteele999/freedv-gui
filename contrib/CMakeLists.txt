# Install icons if we're on most *nix systems.
if(UNIX AND NOT APPLE)
    set(ICON_INSTALL_PREFIX ${CMAKE_INSTALL_PREFIX}/share/icons/hicolor
        CACHE PATH "Prefix to use for installing icons.")
    # From contrib/icon: the smaller sizes are drawn for Windows, the
    # larger ones for Linux.
    foreach(size 16 24 32 48)
        install(FILES icon/Windows/${size}.png
            DESTINATION ${ICON_INSTALL_PREFIX}/${size}x${size}/apps
            RENAME freedv.png)
    endforeach(size)
    foreach(size 64 96 128 256 512)
        install(FILES icon/Linux/${size}.png
            DESTINATION ${ICON_INSTALL_PREFIX}/${size}x${size}/apps
            RENAME freedv.png)
    endforeach(size)

    set(DESKTOP_INSTALL_DIR ${CMAKE_INSTALL_PREFIX}/share/applications
        CACHE PATH "Location to install desktop files.")
    if(W2MWS_PACKAGE)
        install(FILES FreeDV-W2MWS.desktop DESTINATION ${DESKTOP_INSTALL_DIR})
    else()
        install(FILES freedv.desktop DESTINATION ${DESKTOP_INSTALL_DIR})
    endif()
    # Match the AppStream launchable to the desktop identity installed above.
    include(GNUInstallDirs)
    if(W2MWS_PACKAGE)
        file(READ ${CMAKE_CURRENT_SOURCE_DIR}/org.freedv.FreeDV.metainfo.xml _w2mws_metainfo)
        string(REPLACE "org.freedv.FreeDV" "org.freedv.w2mws" _w2mws_metainfo "${_w2mws_metainfo}")
        string(REPLACE "freedv.desktop" "FreeDV-W2MWS.desktop" _w2mws_metainfo "${_w2mws_metainfo}")
        string(REPLACE "<name>FreeDV</name>" "<name>FreeDV W2MWS</name>" _w2mws_metainfo "${_w2mws_metainfo}")
        string(REPLACE "https://github.com/freedv/freedv-gui/blob/master/" "https://github.com/msteele999/freedv-gui/blob/w2mws/" _w2mws_metainfo "${_w2mws_metainfo}")
        string(REPLACE "https://github.com/freedv/freedv-gui" "https://github.com/msteele999/freedv-gui" _w2mws_metainfo "${_w2mws_metainfo}")
        file(WRITE ${CMAKE_CURRENT_BINARY_DIR}/org.freedv.w2mws.metainfo.xml "${_w2mws_metainfo}")
        install(FILES ${CMAKE_CURRENT_BINARY_DIR}/org.freedv.w2mws.metainfo.xml
            DESTINATION ${CMAKE_INSTALL_DATAROOTDIR}/metainfo)
    else()
        install(FILES org.freedv.FreeDV.metainfo.xml
            DESTINATION ${CMAKE_INSTALL_DATAROOTDIR}/metainfo)
    endif()
endif(UNIX AND NOT APPLE)
