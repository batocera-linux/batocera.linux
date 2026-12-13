################################################################################
#
# zycore-c
#
################################################################################

ZYCORE_C_VERSION = v1.5.2
ZYCORE_C_SITE = $(call github,zyantific,zycore-c,$(ZYCORE_C_VERSION))
ZYCORE_C_LICENSE = MIT
ZYCORE_C_LICENSE_FILES = LICENSE
ZYCORE_C_INSTALL_STAGING = YES
ZYCORE_C_INSTALL_TARGET = NO
ZYCORE_C_SUPPORTS_IN_SOURCE_BUILD = NO

ZYCORE_C_CONF_OPTS += -DCMAKE_BUILD_TYPE=Release
ZYCORE_C_CONF_OPTS += -DCMAKE_POSITION_INDEPENDENT_CODE=ON
ZYCORE_C_CONF_OPTS += -DZYCORE_BUILD_SHARED_LIB=OFF

$(eval $(cmake-package))
