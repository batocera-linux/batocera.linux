################################################################################
#
# kodi22-resource-language-sv_se
#
################################################################################

KODI22_RESOURCE_LANGUAGE_SV_SE_VERSION = 11.0.107
KODI22_RESOURCE_LANGUAGE_SV_SE_SOURCE = \
    resource.language.sv_se-$(KODI22_RESOURCE_LANGUAGE_SV_SE_VERSION).zip
KODI22_RESOURCE_LANGUAGE_SV_SE_SITE = \
    https://mirrors.kodi.tv/addons/piers/resource.language.sv_se
KODI22_RESOURCE_LANGUAGE_SV_SE_PLUGINNAME=resource.language.sv_se

KODI22_PLUGIN_TARGET_DIR=$(TARGET_DIR)/usr/share/kodi/addons

define KODI22_RESOURCE_LANGUAGE_SV_SE_EXTRACT_CMDS
	@unzip -q -o \
	$(DL_DIR)/$(KODI22_RESOURCE_LANGUAGE_SV_SE_DL_SUBDIR)/$(KODI22_RESOURCE_LANGUAGE_SV_SE_SOURCE) \
	    -d $(@D)
endef

define KODI22_RESOURCE_LANGUAGE_SV_SE_INSTALL_TARGET_CMDS
	@mkdir -p $(KODI22_PLUGIN_TARGET_DIR)
	@cp -r $(@D)/$(KODI22_RESOURCE_LANGUAGE_SV_SE_PLUGINNAME) \
	    $(KODI22_PLUGIN_TARGET_DIR)
endef

$(eval $(generic-package))
