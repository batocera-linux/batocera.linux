################################################################################
#
# arcadeduck
#
################################################################################

ARCADEDUCK_VERSION = 674671152f856872b08fc44eef8519a667ed9ad3
ARCADEDUCK_SITE = $(call github,StillJC,ArcadeDuck,$(ARCADEDUCK_VERSION))
ARCADEDUCK_LICENSE = GPL-3.0
ARCADEDUCK_LICENSE_FILES = LICENSE
ARCADEDUCK_SUPPORTS_IN_SOURCE_BUILD = NO
ARCADEDUCK_EMULATOR_INFO = arcadeduck.emulator.yml

ARCADEDUCK_DEPENDENCIES += ffmpeg libcurl ecm dbus shaderc spirv-cross
ARCADEDUCK_DEPENDENCIES += qt6base qt6tools qt6svg libbacktrace cpuinfo
ARCADEDUCK_DEPENDENCIES += libsoundtouch webp host-clang host-pkgconf
ARCADEDUCK_DEPENDENCIES += sdl2 zstd libpng jpeg freetype plutosvg
ARCADEDUCK_DEPENDENCIES += fmt xxhash minizip-zlib udev

# Use clang for performance
ARCADEDUCK_CONF_OPTS += -DCMAKE_C_COMPILER=$(HOST_DIR)/bin/clang
ARCADEDUCK_CONF_OPTS += -DCMAKE_CXX_COMPILER=$(HOST_DIR)/bin/clang++
ARCADEDUCK_CONF_OPTS += -DCMAKE_EXE_LINKER_FLAGS="-no-pie -lm -lstdc++"

ARCADEDUCK_CONF_OPTS += -DCMAKE_BUILD_TYPE=Release
ARCADEDUCK_CONF_OPTS += -DBUILD_SHARED_LIBS=FALSE
ARCADEDUCK_CONF_OPTS += -DBUILD_QT_FRONTEND=ON
ARCADEDUCK_CONF_OPTS += -DENABLE_DISCORD_PRESENCE=OFF
ARCADEDUCK_CONF_OPTS += -DUSE_SYSTEM_LIBS=ON
ARCADEDUCK_CONF_OPTS += -DUSE_PLUTOSVG=ON

ifeq ($(BR2_PACKAGE_BATOCERA_WAYLAND),y)
    ARCADEDUCK_CONF_OPTS += -DENABLE_WAYLAND=ON
    ARCADEDUCK_DEPENDENCIES += qt6wayland
else
    ARCADEDUCK_CONF_OPTS += -DENABLE_WAYLAND=OFF
endif

ifeq ($(BR2_PACKAGE_XORG7),y)
    ARCADEDUCK_CONF_OPTS += -DENABLE_X11=ON
else
    ARCADEDUCK_CONF_OPTS += -DENABLE_X11=OFF
endif

ifeq ($(BR2_PACKAGE_BATOCERA_VULKAN),y)
    ARCADEDUCK_CONF_OPTS += -DENABLE_VULKAN=ON
    ARCADEDUCK_DEPENDENCIES += $(if $(BR2_PACKAGE_MESA3D),mesa3d) vulkan-loader
else
    ARCADEDUCK_CONF_OPTS += -DENABLE_VULKAN=OFF
endif

# the tarball has no git history for gen_scmversion.sh
ARCADEDUCK_MAKE_ENV += ARCADEDUCK_CI_BUILD=420

# resources and translations are found next to the binary
define ARCADEDUCK_INSTALL_TARGET_CMDS
    mkdir -p $(TARGET_DIR)/usr/bin/arcadeduck
    $(INSTALL) -D -m 0755 $(@D)/buildroot-build/bin/arcadeduck-qt \
        $(TARGET_DIR)/usr/bin/arcadeduck/arcadeduck-qt
    cp -R $(@D)/buildroot-build/bin/resources $(TARGET_DIR)/usr/bin/arcadeduck/
    if [ -d $(@D)/buildroot-build/bin/translations ]; then \
        cp -R $(@D)/buildroot-build/bin/translations $(TARGET_DIR)/usr/bin/arcadeduck/; \
    fi
    rm -f $(TARGET_DIR)/usr/bin/arcadeduck/resources/gamecontrollerdb.txt
endef

$(eval $(cmake-package))
$(eval $(emulator-info-package))
