################################################################################
#
# kodi22-resource-language-zh_cn
#
################################################################################

KODI22_RESOURCE_LANGUAGE_ZH_CN_VERSION = 11.0.105
KODI22_RESOURCE_LANGUAGE_ZH_CN_SOURCE = resource.language.zh_cn-$(KODI22_RESOURCE_LANGUAGE_ZH_CN_VERSION).zip
KODI22_RESOURCE_LANGUAGE_ZH_CN_SITE = https://mirrors.kodi.tv/addons/piers/resource.language.zh_cn
KODI22_RESOURCE_LANGUAGE_ZH_CN_PLUGINNAME=resource.language.zh_cn

KODI22_PLUGIN_TARGET_DIR=$(TARGET_DIR)/usr/share/kodi/addons

define KODI22_RESOURCE_LANGUAGE_ZH_CN_EXTRACT_CMDS
	@unzip -q -o $(DL_DIR)/$(KODI22_RESOURCE_LANGUAGE_ZH_CN_DL_SUBDIR)/$(KODI22_RESOURCE_LANGUAGE_ZH_CN_SOURCE) -d $(@D)
endef

define KODI22_RESOURCE_LANGUAGE_ZH_CN_INSTALL_TARGET_CMDS
	@mkdir -p $(KODI22_PLUGIN_TARGET_DIR)
	@cp -r $(@D)/$(KODI22_RESOURCE_LANGUAGE_ZH_CN_PLUGINNAME) $(KODI22_PLUGIN_TARGET_DIR)
endef

$(eval $(generic-package))
