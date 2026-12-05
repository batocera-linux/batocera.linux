################################################################################
#
# libretro-colortvgame
#
################################################################################
# Version: 0.2.2 Commits on Nov 29, 2026
LIBRETRO_COLORTVGAME_VERSION = v0.2.2
LIBRETRO_COLORTVGAME_SITE = $(call github,d-cglt,color-tv-game-simulator,$(LIBRETRO_COLORTVGAME_VERSION))
LIBRETRO_COLORTVGAME_LICENSE = MIT
LIBRETRO_COLORTVGAME_LICENSE_FILES = LICENSE
LIBRETRO_COLORTVGAME_SUPPORTS_IN_SOURCE_BUILD = NO
LIBRETRO_COLORTVGAME_DEPENDENCIES = retroarch
LIBRETRO_COLORTVGAME_EMULATOR_INFO = colortvgame.libretro.core.yml

LIBRETRO_COLORTVGAME_CONF_OPTS = -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF

define LIBRETRO_COLORTVGAME_BUILD_CMDS
	$(TARGET_MAKE_ENV) $(MAKE) -C $(@D)/buildroot-build colortvgame_libretro
endef

define LIBRETRO_COLORTVGAME_INSTALL_TARGET_CMDS
	$(INSTALL) -D $(@D)/buildroot-build/colortvgame_libretro.so \
		$(TARGET_DIR)/usr/lib/libretro/colortvgame_libretro.so
	$(INSTALL) -D -m 0644 $(@D)/colortvgame_libretro.info \
		$(TARGET_DIR)/usr/share/libretro/info/colortvgame_libretro.info
	mkdir -p $(TARGET_DIR)/usr/share/batocera/datainit/roms/colortvgame
	cp $(@D)/content/*.ctg $(TARGET_DIR)/usr/share/batocera/datainit/roms/colortvgame/
	cp -r $(LIBRETRO_COLORTVGAME_PKGDIR)/roms/. \
		$(TARGET_DIR)/usr/share/batocera/datainit/roms/colortvgame/
endef

$(eval $(cmake-package))
$(eval $(emulator-info-package))
