################################################################################
#
# make-dynpart-mappings
#
################################################################################

MAKE_DYNPART_MAPPINGS_VERSION = 10.2.4
MAKE_DYNPART_MAPPINGS_SITE = https://gitlab.com/flamingradian/make-dynpart-mappings/-/archive/$(MAKE_DYNPART_MAPPINGS_VERSION)
MAKE_DYNPART_MAPPINGS_SOURCE = make-dynpart-mappings-$(MAKE_DYNPART_MAPPINGS_VERSION).tar.gz
MAKE_DYNPART_MAPPINGS_LICENSE = GPL-3.0-only
MAKE_DYNPART_MAPPINGS_LICENSE_FILES = LICENSE
MAKE_DYNPART_MAPPINGS_DEPENDENCIES = host-pkgconf libmd lvm2 util-linux

# USERSPACE=1 maps the super partition it is given, instead of
# probing every partition for its PARTLABEL before udev is up
define MAKE_DYNPART_MAPPINGS_BUILD_CMDS
	$(TARGET_MAKE_ENV) $(MAKE) -C $(@D) CC="$(TARGET_CC)" \
		CFLAGS="$(TARGET_CFLAGS)" LDFLAGS="$(TARGET_LDFLAGS)" \
		PKG_CONFIG="$(PKG_CONFIG_HOST_BINARY)" USERSPACE=1
endef

define MAKE_DYNPART_MAPPINGS_INSTALL_TARGET_CMDS
	$(INSTALL) -D -m 0755 $(@D)/make-dynpart-mappings \
		$(TARGET_DIR)/usr/bin/make-dynpart-mappings
endef

$(eval $(generic-package))
