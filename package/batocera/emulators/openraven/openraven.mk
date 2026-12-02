################################################################################
#
# openraven
#
################################################################################

OPENRAVEN_VERSION = v1.1.4
OPENRAVEN_SITE = $(call github,wuzzy450,OpenRaven,$(OPENRAVEN_VERSION))
OPENRAVEN_LICENSE = MIT, FMOD EULA (libfmod)
OPENRAVEN_LICENSE_FILES = LICENSE THIRD_PARTY_NOTICES.md
OPENRAVEN_DEPENDENCIES = openblas vulkan-headers xlib_libX11
OPENRAVEN_EMULATOR_INFO = openraven.emulator.yml

define OPENRAVEN_BUILD_CMDS
	rm -f $(@D)/openraven/ravengfx.so $(@D)/openraven/rio2pad.so
	cd $(@D)/openraven && $(TARGET_MAKE_ENV) CC="$(TARGET_CC)" CXX="$(TARGET_CXX)" AR="$(TARGET_AR)" \
		sh -c './fsr2/build_fsr2.sh && ./build.sh'
endef

define OPENRAVEN_INSTALL_TARGET_CMDS
	mkdir -p $(TARGET_DIR)/usr/lib/openraven/presets $(TARGET_DIR)/usr/lib/openraven/lib
	$(INSTALL) -m 0755 $(@D)/openraven/rio2pad.so $(@D)/openraven/ravengfx.so $(TARGET_DIR)/usr/lib/openraven/
	$(INSTALL) -m 0644 $(@D)/openraven/graphics.default.ini $(@D)/openraven/halo_asound.conf \
		$(TARGET_DIR)/usr/lib/openraven/
	$(INSTALL) -m 0644 $(@D)/openraven/presets/*.ini $(TARGET_DIR)/usr/lib/openraven/presets/
	$(INSTALL) -m 0755 $(@D)/openraven/extralibs/libfmod.so.10 $(@D)/openraven/extralibs/libfmodstudio.so.10 \
		$(TARGET_DIR)/usr/lib/openraven/lib/
	# the game links liblapack.so.3, which OpenBLAS provides
	ln -sf ../../libopenblas.so.0 $(TARGET_DIR)/usr/lib/openraven/lib/liblapack.so.3
endef

$(eval $(generic-package))
$(eval $(emulator-info-package))
