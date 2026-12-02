################################################################################
#
# es-theme-carbon
#
################################################################################
# Version: Commits on Dec 2, 2026
ES_THEME_CARBON_VERSION = 01490373475d1622e3fe90505cf294c0ad885976
ES_THEME_CARBON_SITE = $(call github,fabricecaruso,es-theme-carbon,$(ES_THEME_CARBON_VERSION))

define ES_THEME_CARBON_INSTALL_TARGET_CMDS
    mkdir -p $(TARGET_DIR)/usr/share/emulationstation/themes/es-theme-carbon
    cp -r $(@D)/* $(TARGET_DIR)/usr/share/emulationstation/themes/es-theme-carbon
endef

$(eval $(generic-package))
