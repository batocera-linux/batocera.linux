################################################################################
#
# gxvk
#
################################################################################

GXVK_VERSION = 0.1
GXVK_SOURCE = gxvk-v$(GXVK_VERSION).zip
GXVK_SITE = https://github.com/CkNoSFeRaTU/gxvk/releases/download/v$(GXVK_VERSION)
GXVK_LICENSE = zlib/libpng

define GXVK_EXTRACT_CMDS
	mkdir -p $(@D) && cd $(@D) && unzip -x $(DL_DIR)/$(GXVK_DL_SUBDIR)/$(GXVK_SOURCE)
endef

define GXVK_INSTALL_TARGET_CMDS
	mkdir -p $(TARGET_DIR)/usr/wine/dxvk/x32
	cp -p $(@D)/x32/glide.dll $(@D)/x32/glide2x.dll $(@D)/x32/glide3x.dll \
		$(TARGET_DIR)/usr/wine/dxvk/x32/
endef

$(eval $(generic-package))
