################################################################################
#
# libretro-beetle-psx
#
################################################################################
# Version: Commits on Dec 21, 2026
LIBRETRO_BEETLE_PSX_VERSION = 0e58788ab10521f18a96c5b0a956589044a7c6c1
LIBRETRO_BEETLE_PSX_SITE = $(call github,libretro,beetle-psx-libretro,$(LIBRETRO_BEETLE_PSX_VERSION))
LIBRETRO_BEETLE_PSX_LICENSE = GPLv2
LIBRETRO_BEETLE_PSX_DEPENDENCIES += retroarch
LIBRETRO_BEETLE_PSX_EMULATOR_INFO = mednafen_psx.libretro.core.yml

LIBRETRO_BEETLE_PSX_PLATFORM = $(LIBRETRO_PLATFORM)

ifeq ($(BR2_PACKAGE_BATOCERA_TARGET_BCM2711),y)
LIBRETRO_BEETLE_PSX_PLATFORM = rpi4_64
else ifeq ($(BR2_PACKAGE_BATOCERA_TARGET_BCM2712),y)
LIBRETRO_BEETLE_PSX_PLATFORM = rpi5_64
else ifeq ($(BR2_aarch64)$(BR2_riscv),y)
LIBRETRO_BEETLE_PSX_PLATFORM = unix-gles
else ifeq ($(BR2_x86_64),y)
LIBRETRO_BEETLE_PSX_PLATFORM = unix
endif

LIBRETRO_BEETLE_PSX_EXTRAOPT =
LIBRETRO_BEETLE_PSX_OUTFILE = mednafen_psx_libretro.so

ifneq ($(filter rpi4_64 rpi5_64,$(LIBRETRO_BEETLE_PSX_PLATFORM)),)
# Lightrec force-includes system headers before rthreads.c can define _GNU_SOURCE.
LIBRETRO_BEETLE_PSX_EXTRAOPT += EXTRA_FLAGS=-D_GNU_SOURCE
endif

# Batocera - SBC required_hw_api = "OpenGL Core >= 3.3 | Vulkan >= 1.0"
ifeq ($(BR2_PACKAGE_BATOCERA_VULKAN)$(BR2_PACKAGE_BATOCERA_GLES3),yy)
LIBRETRO_BEETLE_PSX_EXTRAOPT += HAVE_HW=1
LIBRETRO_BEETLE_PSX_OUTFILE = mednafen_psx_hw_libretro.so
# Only force GLES/GLES3 flags if we are NOT on a x86 device
ifeq ($(BR2_x86_64),)
    LIBRETRO_BEETLE_PSX_EXTRAOPT += GLES=1 GLES3=1
endif
endif

define LIBRETRO_BEETLE_PSX_BUILD_CMDS
    $(TARGET_CONFIGURE_OPTS) $(MAKE) CXX="$(TARGET_CXX)" CC="$(TARGET_CC)" \
        -C $(@D) -f Makefile $(LIBRETRO_BEETLE_PSX_EXTRAOPT) \
        platform="$(LIBRETRO_BEETLE_PSX_PLATFORM)" \
        GIT_VERSION="-$(shell echo $(LIBRETRO_BEETLE_PSX_VERSION) | cut -c 1-7)"
endef

define LIBRETRO_BEETLE_PSX_INSTALL_TARGET_CMDS
	$(INSTALL) -D $(@D)/$(LIBRETRO_BEETLE_PSX_OUTFILE) \
		$(TARGET_DIR)/usr/lib/libretro/mednafen_psx_libretro.so
endef

$(eval $(generic-package))
$(eval $(emulator-info-package))
