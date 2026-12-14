################################################################################
#
# kodi22-p8-platform
#
################################################################################

KODI22_P8_PLATFORM_VERSION = cee64e9dc0b69e8d286dc170a78effaabfa09c44
KODI22_P8_PLATFORM_SITE = $(call github,xbmc,platform,$(KODI22_P8_PLATFORM_VERSION))
KODI22_P8_PLATFORM_LICENSE = GPL-2.0+
KODI22_P8_PLATFORM_LICENSE_FILES = LICENSE.md
KODI22_P8_PLATFORM_DEPENDENCIES = kodi22

$(eval $(cmake-package))
