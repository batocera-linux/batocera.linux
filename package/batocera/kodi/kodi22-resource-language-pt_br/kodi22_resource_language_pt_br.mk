################################################################################
#
# kodi22-resource-language-pt_br
#
################################################################################

KODI22_RESOURCE_LANGUAGE_PT_BR_VERSION = 11.0.110
KODI22_RESOURCE_LANGUAGE_PT_BR_SOURCE = \
    resource.language.pt_br-$(KODI22_RESOURCE_LANGUAGE_PT_BR_VERSION).zip
KODI22_RESOURCE_LANGUAGE_PT_BR_SITE = \
    https://mirrors.kodi.tv/addons/piers/resource.language.pt_br
KODI22_RESOURCE_LANGUAGE_PT_BR_PLUGINNAME=resource.language.pt_br

KODI22_PLUGIN_TARGET_DIR=$(TARGET_DIR)/usr/share/kodi/addons

define KODI22_RESOURCE_LANGUAGE_PT_BR_EXTRACT_CMDS
	@unzip -q -o \
	    $(DL_DIR)/$(KODI22_RESOURCE_LANGUAGE_PT_BR_DL_SUBDIR)/$(KODI22_RESOURCE_LANGUAGE_PT_BR_SOURCE) \
	    -d $(@D)
endef

define KODI22_RESOURCE_LANGUAGE_PT_BR_INSTALL_TARGET_CMDS
	@mkdir -p $(KODI22_PLUGIN_TARGET_DIR)
	@cp -r $(@D)/$(KODI22_RESOURCE_LANGUAGE_PT_BR_PLUGINNAME) \
	    $(KODI22_PLUGIN_TARGET_DIR)
endef

$(eval $(generic-package))
