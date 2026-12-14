################################################################################
#
# kodi22-resource-language-eu_es
#
################################################################################

KODI22_RESOURCE_LANGUAGE_EU_ES_VERSION = 11.0.82
KODI22_RESOURCE_LANGUAGE_EU_ES_SOURCE = \
    resource.language.eu_es-$(KODI22_RESOURCE_LANGUAGE_EU_ES_VERSION).zip
KODI22_RESOURCE_LANGUAGE_EU_ES_SITE = \
    https://mirrors.kodi.tv/addons/piers/resource.language.eu_es
KODI22_RESOURCE_LANGUAGE_EU_ES_PLUGINNAME=resource.language.eu_es

KODI22_PLUGIN_TARGET_DIR=$(TARGET_DIR)/usr/share/kodi/addons

define KODI22_RESOURCE_LANGUAGE_EU_ES_EXTRACT_CMDS
	@unzip -q -o \
	$(DL_DIR)/$(KODI22_RESOURCE_LANGUAGE_EU_ES_DL_SUBDIR)/$(KODI22_RESOURCE_LANGUAGE_EU_ES_SOURCE) \
	    -d $(@D)
endef

define KODI22_RESOURCE_LANGUAGE_EU_ES_INSTALL_TARGET_CMDS
	@mkdir -p $(KODI22_PLUGIN_TARGET_DIR)
	@cp -r $(@D)/$(KODI22_RESOURCE_LANGUAGE_EU_ES_PLUGINNAME) \
	    $(KODI22_PLUGIN_TARGET_DIR)
endef

$(eval $(generic-package))
