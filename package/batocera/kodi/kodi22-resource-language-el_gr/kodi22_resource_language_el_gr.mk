################################################################################
#
# kodi22-resource-language-el_gr
#
################################################################################

KODI22_RESOURCE_LANGUAGE_EL_GR_VERSION = 11.0.85
KODI22_RESOURCE_LANGUAGE_EL_GR_SOURCE = \
    resource.language.el_gr-$(KODI22_RESOURCE_LANGUAGE_EL_GR_VERSION).zip
KODI22_RESOURCE_LANGUAGE_EL_GR_SITE = \
    https://mirrors.kodi.tv/addons/piers/resource.language.el_gr
KODI22_RESOURCE_LANGUAGE_EL_GR_PLUGINNAME=resource.language.el_gr

KODI22_PLUGIN_TARGET_DIR=$(TARGET_DIR)/usr/share/kodi/addons

define KODI22_RESOURCE_LANGUAGE_EL_GR_EXTRACT_CMDS
	@unzip -q -o \
	$(DL_DIR)/$(KODI22_RESOURCE_LANGUAGE_EL_GR_DL_SUBDIR)/$(KODI22_RESOURCE_LANGUAGE_EL_GR_SOURCE) \
	    -d $(@D)
endef

define KODI22_RESOURCE_LANGUAGE_EL_GR_INSTALL_TARGET_CMDS
	@mkdir -p $(KODI22_PLUGIN_TARGET_DIR)
	@cp -r $(@D)/$(KODI22_RESOURCE_LANGUAGE_EL_GR_PLUGINNAME) \
	    $(KODI22_PLUGIN_TARGET_DIR)
endef

$(eval $(generic-package))
