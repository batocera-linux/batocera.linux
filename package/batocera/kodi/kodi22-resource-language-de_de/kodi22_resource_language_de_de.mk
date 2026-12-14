################################################################################
#
# kodi22-resource-language-de_de
#
################################################################################

KODI22_RESOURCE_LANGUAGE_DE_DE_VERSION = 11.0.114
KODI22_RESOURCE_LANGUAGE_DE_DE_SOURCE = \
    resource.language.de_de-$(KODI22_RESOURCE_LANGUAGE_DE_DE_VERSION).zip
KODI22_RESOURCE_LANGUAGE_DE_DE_SITE = \
    https://mirrors.kodi.tv/addons/piers/resource.language.de_de
KODI22_RESOURCE_LANGUAGE_DE_DE_PLUGINNAME=resource.language.de_de

KODI22_PLUGIN_TARGET_DIR=$(TARGET_DIR)/usr/share/kodi/addons

define KODI22_RESOURCE_LANGUAGE_DE_DE_EXTRACT_CMDS
	@unzip -q -o \
	$(DL_DIR)/$(KODI22_RESOURCE_LANGUAGE_DE_DE_DL_SUBDIR)/$(KODI22_RESOURCE_LANGUAGE_DE_DE_SOURCE) \
	    -d $(@D)
endef

define KODI22_RESOURCE_LANGUAGE_DE_DE_INSTALL_TARGET_CMDS
	@mkdir -p $(KODI22_PLUGIN_TARGET_DIR)
	@cp -r $(@D)/$(KODI22_RESOURCE_LANGUAGE_DE_DE_PLUGINNAME) \
	    $(KODI22_PLUGIN_TARGET_DIR)
endef

$(eval $(generic-package))
