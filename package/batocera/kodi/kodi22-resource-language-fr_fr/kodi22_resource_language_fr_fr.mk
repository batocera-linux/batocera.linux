################################################################################
#
# kodi22-resource-language-fr_fr
#
################################################################################

KODI22_RESOURCE_LANGUAGE_FR_FR_VERSION = 11.0.112
KODI22_RESOURCE_LANGUAGE_FR_FR_SOURCE = resource.language.fr_fr-$(KODI22_RESOURCE_LANGUAGE_FR_FR_VERSION).zip
KODI22_RESOURCE_LANGUAGE_FR_FR_SITE = https://mirrors.kodi.tv/addons/piers/resource.language.fr_fr
KODI22_RESOURCE_LANGUAGE_FR_FR_PLUGINNAME=resource.language.fr_fr

KODI22_PLUGIN_TARGET_DIR=$(TARGET_DIR)/usr/share/kodi/addons

define KODI22_RESOURCE_LANGUAGE_FR_FR_EXTRACT_CMDS
	@unzip -q -o $(DL_DIR)/$(KODI22_RESOURCE_LANGUAGE_FR_FR_DL_SUBDIR)/$(KODI22_RESOURCE_LANGUAGE_FR_FR_SOURCE) -d $(@D)
endef

define KODI22_RESOURCE_LANGUAGE_FR_FR_INSTALL_TARGET_CMDS
	@mkdir -p $(KODI22_PLUGIN_TARGET_DIR)
	@cp -r $(@D)/$(KODI22_RESOURCE_LANGUAGE_FR_FR_PLUGINNAME) $(KODI22_PLUGIN_TARGET_DIR)
endef

$(eval $(generic-package))
