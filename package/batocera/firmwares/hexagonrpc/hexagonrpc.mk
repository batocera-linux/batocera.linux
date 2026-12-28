################################################################################
#
# hexagonrpc
#
################################################################################

HEXAGONRPC_VERSION = 0.5.0
HEXAGONRPC_SITE = $(call github,linux-msm,hexagonrpc,v$(HEXAGONRPC_VERSION))
HEXAGONRPC_LICENSE = GPL-3.0+
HEXAGONRPC_LICENSE_FILES = COPYING

define HEXAGONRPC_INSTALL_INIT_SYSV
	$(INSTALL) -D -m 0755 $(HEXAGONRPC_PKGDIR)/S28hexagonrpcd \
		$(TARGET_DIR)/etc/init.d/S28hexagonrpcd
endef

$(eval $(meson-package))
