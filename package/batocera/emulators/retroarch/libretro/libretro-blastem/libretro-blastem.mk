################################################################################
#
# libretro-blastem
#
################################################################################
# Version: Commits on Nov 25, 2026
LIBRETRO_BLASTEM_VERSION = 1935a96634f89ff43ee43bcdbeb1d7257c70afdb
LIBRETRO_BLASTEM_SITE = $(call github,libretro,blastem,$(LIBRETRO_BLASTEM_VERSION))
LIBRETRO_BLASTEM_LICENSE = GPLv3
LIBRETRO_BLASTEM_DEPENDENCIES += retroarch
LIBRETRO_BLASTEM_EMULATOR_INFO = blastem.libretro.core.yml

LIBRETRO_BLASTEM_EXTRAOPTS=""

ifeq ($(BR2_x86_64),y)
LIBRETRO_BLASTEM_EXTRAOPTS=CPU=x86_64
else  ifeq ($(BR2_x86_i686),y)
LIBRETRO_BLASTEM_EXTRAOPTS=CPU=i686
endif

define LIBRETRO_BLASTEM_BUILD_CMDS
    $(SED) "s+CPU:=i686+CPU?=i686+g" $(@D)/Makefile
	$(TARGET_CONFIGURE_OPTS) $(MAKE) CXX="$(TARGET_CXX)" CC="$(TARGET_CC)" \
	    -C $(@D) libblastem.so $(LIBRETRO_BLASTEM_EXTRAOPTS)
endef

define LIBRETRO_BLASTEM_INSTALL_TARGET_CMDS
	$(INSTALL) -D $(@D)/libblastem.so \
		$(TARGET_DIR)/usr/lib/libretro/blastem_libretro.so
endef

$(eval $(generic-package))
$(eval $(emulator-info-package))