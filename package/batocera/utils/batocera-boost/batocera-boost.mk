################################################################################
#
# batocera-boost
#
################################################################################

BATOCERA_BOOST_VERSION = 1.0
BATOCERA_BOOST_LICENSE = GPL-3.0
BATOCERA_BOOST_SOURCE =

define BATOCERA_BOOST_INSTALL_TARGET_CMDS
	$(INSTALL) -m 0755 -D $(BATOCERA_BOOST_PKGDIR)/batocera-boost.py $(TARGET_DIR)/usr/bin/batocera-boost
	$(INSTALL) -m 0755 -D $(BATOCERA_BOOST_PKGDIR)/S96boost $(TARGET_DIR)/etc/init.d/S96boost
	for f in "Performance Boost" "Performance Boost (show FPS)" "Revert Performance Boost"; do \
		$(INSTALL) -m 0755 -D "$(BATOCERA_BOOST_PKGDIR)/$$f.sh" "$(TARGET_DIR)/usr/share/batocera/boost/$$f.sh"; \
	done
endef

$(eval $(generic-package))
