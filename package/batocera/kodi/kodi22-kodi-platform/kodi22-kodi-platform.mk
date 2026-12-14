################################################################################
#
# kodi22-kodi-platform
#
################################################################################

KODI22_KODI_PLATFORM_VERSION = 809c5e9d711e378561440a896fcb7dbcd009eb3d
KODI22_KODI_PLATFORM_SITE = $(call github,xbmc,kodi-platform,$(KODI22_KODI_PLATFORM_VERSION))
KODI22_KODI_PLATFORM_LICENSE = GPL-2.0+
KODI22_KODI_PLATFORM_LICENSE_FILES = LICENSE.md
KODI22_KODI_PLATFORM_DEPENDENCIES = kodi22

$(eval $(cmake-package))
