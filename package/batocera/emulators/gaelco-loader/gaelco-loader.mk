################################################################################
#
# gaelco-loader
#
################################################################################

GAELCO_LOADER_VERSION = d6d8bc4ae9fb6bcea0d1af45102a2243b509d9b3
GAELCO_LOADER_SITE = $(call github,bobbydilley,gaelco-loader,$(GAELCO_LOADER_VERSION))
GAELCO_LOADER_LICENSE = CC-BY-NC-SA-4.0
GAELCO_LOADER_LICENSE_FILES = LICENSE
GAELCO_LOADER_EMULATOR_INFO = gaelco-loader.emulator.yml

ifeq ($(BR2_x86_64)$(BR2_aarch64),y)
# The 32-bit binaries are built by the wow64 (i386) pass and shipped in the wine-x86 bundle
GAELCO_LOADER_DEPENDENCIES = wine-x86

define GAELCO_LOADER_CONFIGURE_CMDS
	:
endef
define GAELCO_LOADER_BUILD_CMDS
	:
endef
define GAELCO_LOADER_INSTALL_TARGET_CMDS
	:
endef
endif

ifeq ($(BR2_aarch64),y)
GAELCO_LOADER_DEPENDENCIES += box64
endif

ifeq ($(BR2_i386),y)
GAELCO_LOADER_DEPENDENCIES = libchdr sdl2 xlib_libX11 xlib_libXxf86vm

# find_program() ignores the sysroot, so point CMake at the target sdl2-config
GAELCO_LOADER_CONF_OPTS = -DSDL2_CONFIG=$(STAGING_DIR)/usr/bin/sdl2-config
# The preload wraps both open and open64, which 64-bit off_t would turn into one symbol
GAELCO_LOADER_CONF_OPTS += \
	-DCMAKE_C_FLAGS="$(filter-out -D_FILE_OFFSET_BITS=64,$(TARGET_CFLAGS))"

define GAELCO_LOADER_INSTALL_TARGET_CMDS
	mkdir -p $(TARGET_DIR)/usr/bin/gaelco-loader
	cp -fv $(GAELCO_LOADER_BUILDDIR)/gaelco $(TARGET_DIR)/usr/bin/gaelco-loader/
	cp -fv $(GAELCO_LOADER_BUILDDIR)/gaelco-preload.so $(TARGET_DIR)/usr/bin/gaelco-loader/
endef
endif

$(eval $(cmake-package))
$(eval $(emulator-info-package))
