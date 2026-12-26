################################################################################
#
# EKA2L1
#
################################################################################
# Version: Commits on Nov 4, 2026
EKA2L1_VERSION = 151b39cdde3feb202aabb0842f8b103048d428d7
EKA2L1_SITE = https://github.com/EKA2L1/EKA2L1.git
EKA2L1_SITE_METHOD=git
EKA2L1_GIT_SUBMODULES=YES
EKA2L1_LICENSE = GPLv3
EKA2L1_LICENSE_FILES = LICENSE
EKA2L1_DEPENDENCIES = ffmpeg qt6base qt6multimedia qt6svg qt6tools sdl2
EKA2L1_EMULATOR_INFO = eka2l1.emulator.yml

EKA2L1_SUPPORTS_IN_SOURCE_BUILD = NO

EKA2L1_CONF_OPTS += -DCMAKE_BUILD_TYPE=Release
EKA2L1_CONF_OPTS += -DBUILD_SHARED_LIBS=OFF
EKA2L1_CONF_OPTS += -DEKA2L1_ENABLE_SCRIPTING_ABILITY=OFF
EKA2L1_CONF_OPTS += -DEKA2L1_BUILD_TOOLS=OFF
EKA2L1_CONF_OPTS += -DEKA2L1_BUILD_TESTS=OFF
EKA2L1_CONF_OPTS += -DEKA2L1_ENABLE_DISCORD_RICH_PRESENCE=OFF
EKA2L1_CONF_OPTS += -DEKA2L1_ENABLE_QT_CAMERA=OFF
EKA2L1_CONF_OPTS += -DENABLE_PROGRAMS=OFF # for mbedtls
EKA2L1_CONF_OPTS += -DEKA2L1_USE_SYSTEM_FFMPEG=ON

ifeq ($(BR2_PACKAGE_BATOCERA_WAYLAND),y)
    EKA2L1_DEPENDENCIES += wayland qt6wayland
endif

ifeq ($(BR2_PACKAGE_XORG7),y)
    EKA2L1_DEPENDENCIES += xlib_libX11
endif

# evmapy turns the pad into the keyboard keys EKA2L1 reads (j2me has other emulators)
define EKA2L1_INSTALL_TARGET_CMDS
    mkdir -p $(TARGET_DIR)/usr/eka2l1
    $(TARGET_STRIP) $(@D)/buildroot-build/bin/eka2l1_qt
    cp -R $(@D)/buildroot-build/bin/* \
                $(TARGET_DIR)/usr/eka2l1/
    mkdir -p $(TARGET_DIR)/usr/share/evmapy
    $(INSTALL) -m 0644 $(BR2_EXTERNAL_BATOCERA_PATH)/package/batocera/emulators/eka2l1/eka2l1.keys \
        $(TARGET_DIR)/usr/share/evmapy/ngage.keys
    $(INSTALL) -m 0644 $(BR2_EXTERNAL_BATOCERA_PATH)/package/batocera/emulators/eka2l1/eka2l1.keys \
        $(TARGET_DIR)/usr/share/evmapy/symbian.keys
    $(INSTALL) -m 0644 $(BR2_EXTERNAL_BATOCERA_PATH)/package/batocera/emulators/eka2l1/eka2l1.keys \
        $(TARGET_DIR)/usr/share/evmapy/j2me.eka2l1.keys
endef

$(eval $(cmake-package))
$(eval $(emulator-info-package))
