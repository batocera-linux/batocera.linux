################################################################################
#
# es-theme-carbon
#
################################################################################
# Version: Commits on Dec 6, 2026
ES_THEME_CARBON_VERSION = f58038ef7797d87904fea1ca2d8bdf5c52721a0b
ES_THEME_CARBON_SITE = $(call github,fabricecaruso,es-theme-carbon,$(ES_THEME_CARBON_VERSION))

define ES_THEME_CARBON_INSTALL_TARGET_CMDS
    mkdir -p $(TARGET_DIR)/usr/share/emulationstation/themes/es-theme-carbon
    cp -r $(@D)/* $(TARGET_DIR)/usr/share/emulationstation/themes/es-theme-carbon
endef

$(eval $(generic-package))
