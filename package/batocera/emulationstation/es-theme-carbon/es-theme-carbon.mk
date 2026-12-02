################################################################################
#
# es-theme-carbon
#
################################################################################
# Version: Commits on Dec 1, 2026
ES_THEME_CARBON_VERSION = 58399d91a3b46ef4b70919c9fcb9c10323d5a550
ES_THEME_CARBON_SITE = $(call github,fabricecaruso,es-theme-carbon,$(ES_THEME_CARBON_VERSION))

define ES_THEME_CARBON_INSTALL_TARGET_CMDS
    mkdir -p $(TARGET_DIR)/usr/share/emulationstation/themes/es-theme-carbon
    cp -r $(@D)/* $(TARGET_DIR)/usr/share/emulationstation/themes/es-theme-carbon
endef

$(eval $(generic-package))
