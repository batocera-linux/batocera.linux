################################################################################
#
# libretro-desmume
#
################################################################################
# Version: Commits on Sep 20, 2026
LIBRETRO_DESMUME_VERSION = 95b4d798731caa809125b6c3c11d17cc332ff6ef
LIBRETRO_DESMUME_SITE = $(call github,libretro,desmume,$(LIBRETRO_DESMUME_VERSION))
LIBRETRO_DESMUME_LICENSE = GPLv2

LIBRETRO_DESMUME_DEPENDENCIES = libpcap retroarch
LIBRETRO_DESMUME_EMULATOR_INFO = desmume.libretro.core.yml

define LIBRETRO_DESMUME_BUILD_CMDS
	$(TARGET_CONFIGURE_OPTS) $(MAKE) CXX="$(TARGET_CXX)" CC="$(TARGET_CC)" \
	    -C $(@D)/desmume/src/frontend/libretro \
		-f Makefile platform="$(LIBRETRO_PLATFORM)"
endef

define LIBRETRO_DESMUME_INSTALL_TARGET_CMDS
	$(INSTALL) -D $(@D)/desmume/src/frontend/libretro/desmume_libretro.so \
		$(TARGET_DIR)/usr/lib/libretro/desmume_libretro.so
endef

$(eval $(generic-package))
$(eval $(emulator-info-package))