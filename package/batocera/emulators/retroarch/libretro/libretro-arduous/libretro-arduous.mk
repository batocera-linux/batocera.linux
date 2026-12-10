################################################################################
#
# libretro-arduous
#
################################################################################
# Version: Commits on Sep 20, 2026
LIBRETRO_ARDUOUS_VERSION = 831b83e67ad46e8c86b8165649ff81bc6fc6c157
LIBRETRO_ARDUOUS_SITE = https://github.com/libretro/arduous.git
LIBRETRO_ARDUOUS_SITE_METHOD=git
LIBRETRO_ARDUOUS_GIT_SUBMODULES=YES
LIBRETRO_ARDUOUS_LICENSE = GPLv2
LIBRETRO_ARDUOUS_DEPENDENCIES += retroarch
LIBRETRO_ARDUOUS_EMULATOR_INFO = arduous.libretro.core.yml

define LIBRETRO_ARDUOUS_INSTALL_TARGET_CMDS
    $(INSTALL) -D $(@D)/arduous_libretro.so \
		$(TARGET_DIR)/usr/lib/libretro/arduous_libretro.so
endef

$(eval $(cmake-package))
$(eval $(emulator-info-package))