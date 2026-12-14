################################################################################
#
# kodi22-resource-language-tr_tr
#
################################################################################

KODI22_RESOURCE_LANGUAGE_TR_TR_VERSION = 11.0.99
KODI22_RESOURCE_LANGUAGE_TR_TR_SOURCE = \
    resource.language.tr_tr-$(KODI22_RESOURCE_LANGUAGE_TR_TR_VERSION).zip
KODI22_RESOURCE_LANGUAGE_TR_TR_SITE = \
    https://mirrors.kodi.tv/addons/piers/resource.language.tr_tr
KODI22_RESOURCE_LANGUAGE_TR_TR_PLUGINNAME=resource.language.tr_tr

KODI22_PLUGIN_TARGET_DIR=$(TARGET_DIR)/usr/share/kodi/addons

define KODI22_RESOURCE_LANGUAGE_TR_TR_EXTRACT_CMDS
	@unzip -q -o \
	$(DL_DIR)/$(KODI22_RESOURCE_LANGUAGE_TR_TR_DL_SUBDIR)/$(KODI22_RESOURCE_LANGUAGE_TR_TR_SOURCE) \
	    -d $(@D)
endef

define KODI22_RESOURCE_LANGUAGE_TR_TR_INSTALL_TARGET_CMDS
	@mkdir -p $(KODI22_PLUGIN_TARGET_DIR)
	@cp -r $(@D)/$(KODI22_RESOURCE_LANGUAGE_TR_TR_PLUGINNAME) \
	    $(KODI22_PLUGIN_TARGET_DIR)
endef

$(eval $(generic-package))
