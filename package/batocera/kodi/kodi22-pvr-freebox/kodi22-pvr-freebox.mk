################################################################################
#
# kodi22-pvr-freebox
#
################################################################################

KODI22_PVR_FREEBOX_VERSION = 22.2.2-Piers
KODI22_PVR_FREEBOX_SITE = $(call github,aassif,pvr.freebox,$(KODI22_PVR_FREEBOX_VERSION))
KODI22_PVR_FREEBOX_LICENSE = MIT
KODI22_PVR_FREEBOX_DEPENDENCIES = kodi json-for-modern-cpp

$(eval $(cmake-package))
