################################################################################
#
# kodi22-resource-language-it_it
#
################################################################################

KODI22_RESOURCE_LANGUAGE_IT_IT_VERSION = 11.0.114
KODI22_RESOURCE_LANGUAGE_IT_IT_SOURCE = \
    resource.language.it_it-$(KODI22_RESOURCE_LANGUAGE_IT_IT_VERSION).zip
KODI22_RESOURCE_LANGUAGE_IT_IT_SITE = \
    https://mirrors.kodi.tv/addons/piers/resource.language.it_it
KODI22_RESOURCE_LANGUAGE_IT_IT_PLUGINNAME=resource.language.it_it

KODI22_PLUGIN_TARGET_DIR=$(TARGET_DIR)/usr/share/kodi/addons

define KODI22_RESOURCE_LANGUAGE_IT_IT_EXTRACT_CMDS
	@unzip -q -o \
	$(DL_DIR)/$(KODI22_RESOURCE_LANGUAGE_IT_IT_DL_SUBDIR)/$(KODI22_RESOURCE_LANGUAGE_IT_IT_SOURCE) \
	    -d $(@D)
endef

define KODI22_RESOURCE_LANGUAGE_IT_IT_INSTALL_TARGET_CMDS
	@mkdir -p $(KODI22_PLUGIN_TARGET_DIR)
	@cp -r $(@D)/$(KODI22_RESOURCE_LANGUAGE_IT_IT_PLUGINNAME) \
	    $(KODI22_PLUGIN_TARGET_DIR)
endef

$(eval $(generic-package))
