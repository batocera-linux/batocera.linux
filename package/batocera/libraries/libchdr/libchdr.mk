################################################################################
#
# libchdr
#
################################################################################
# Version: Commits on Nov 28, 2026
LIBCHDR_VERSION = 72db197125ab29f1ef3bec4066884ec0e10851c8
LIBCHDR_SITE = $(call github,rtissera,libchdr,$(LIBCHDR_VERSION))
LIBCHDR_LICENSE = BSD-3-Clause
LIBCHDR_LICENSE_FILES = LICENSE.txt
LIBCHDR_DEPENDENCIES = zlib zstd
LIBCHDR_SUPPORTS_IN_SOURCE_BUILD = NO
LIBCHDR_INSTALL_STAGING = YES

LIBCHDR_CONF_OPTS += -DBUILD_SHARED_LIBS=ON -DCMAKE_BUILD_TYPE=Release
LIBCHDR_CONF_OPTS += -DWITH_SYSTEM_ZLIB=ON -DWITH_SYSTEM_ZSTD=ON -DCHDR_WANT_TESTS=OFF

$(eval $(cmake-package))
