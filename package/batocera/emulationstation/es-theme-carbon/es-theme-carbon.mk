################################################################################
#
# es-theme-carbon
#
################################################################################
# Version: Commits on Dec 7, 2026
ES_THEME_CARBON_VERSION = 65bbd5a0fc8bb7c65de029a7f676635c2caaebd3
ES_THEME_CARBON_SITE = $(call github,fabricecaruso,es-theme-carbon,$(ES_THEME_CARBON_VERSION))

define ES_THEME_CARBON_INSTALL_TARGET_CMDS
    mkdir -p $(TARGET_DIR)/usr/share/emulationstation/themes/es-theme-carbon
    cp -r $(@D)/* $(TARGET_DIR)/usr/share/emulationstation/themes/es-theme-carbon
endef

$(eval $(generic-package))
