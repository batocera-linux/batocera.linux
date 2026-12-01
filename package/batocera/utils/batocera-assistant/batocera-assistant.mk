################################################################################
#
# batocera-assistant
#
################################################################################

BATOCERA_ASSISTANT_VERSION = 1.0
BATOCERA_ASSISTANT_LICENSE = GPL-3.0
BATOCERA_ASSISTANT_SOURCE =

define BATOCERA_ASSISTANT_INSTALL_TARGET_CMDS
	$(INSTALL) -m 0755 -D $(BATOCERA_ASSISTANT_PKGDIR)/batocera-assistant $(TARGET_DIR)/usr/bin/batocera-assistant
	$(INSTALL) -m 0644 -D $(BATOCERA_ASSISTANT_PKGDIR)/CLAUDE.md $(TARGET_DIR)/usr/share/batocera/assistant/CLAUDE.md
	$(INSTALL) -m 0755 -D "$(BATOCERA_ASSISTANT_PKGDIR)/AI Assistant.sh" "$(TARGET_DIR)/usr/share/batocera/assistant/AI Assistant.sh"
	$(INSTALL) -m 0644 -D "$(BATOCERA_ASSISTANT_PKGDIR)/AI Assistant.sh.keys" "$(TARGET_DIR)/usr/share/batocera/assistant/AI Assistant.sh.keys"
	$(INSTALL) -m 0755 -D $(BATOCERA_ASSISTANT_PKGDIR)/S95assistant $(TARGET_DIR)/etc/init.d/S95assistant
endef

$(eval $(generic-package))
