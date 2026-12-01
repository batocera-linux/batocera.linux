################################################################################
#
# batocera-health
#
################################################################################

BATOCERA_HEALTH_VERSION = 1.0
BATOCERA_HEALTH_LICENSE = GPL-3.0
BATOCERA_HEALTH_SOURCE =

define BATOCERA_HEALTH_INSTALL_TARGET_CMDS
	$(INSTALL) -m 0755 -D $(BATOCERA_HEALTH_PKGDIR)/batocera_health.py $(TARGET_DIR)/usr/bin/batocera-health
	$(INSTALL) -m 0755 -D $(BATOCERA_HEALTH_PKGDIR)/S94health $(TARGET_DIR)/etc/init.d/S94health
endef

# pop-ups above the game; without GTK they go through EmulationStation
ifeq ($(BR2_PACKAGE_LIBGTK3),y)
define BATOCERA_HEALTH_INSTALL_TOAST
	$(INSTALL) -m 0755 -D $(BATOCERA_HEALTH_PKGDIR)/batocera-toast.py $(TARGET_DIR)/usr/bin/batocera-toast
endef
BATOCERA_HEALTH_POST_INSTALL_TARGET_HOOKS += BATOCERA_HEALTH_INSTALL_TOAST
endif

$(eval $(generic-package))
