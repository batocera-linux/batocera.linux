################################################################################
#
# batocera-musicd
#
################################################################################

BATOCERA_MUSICD_VERSION = 1.0
BATOCERA_MUSICD_SOURCE =
BATOCERA_MUSICD_LICENSE = GPL-3.0

define BATOCERA_MUSICD_INSTALL_TARGET_CMDS
	$(INSTALL) -Dm755 $(BR2_EXTERNAL_BATOCERA_PATH)/package/batocera/utils/batocera-musicd/batocera-musicd \
	    $(TARGET_DIR)/usr/bin/batocera-musicd
	$(INSTALL) -Dm755 $(BR2_EXTERNAL_BATOCERA_PATH)/package/batocera/utils/batocera-musicd/musicd-service \
	    $(TARGET_DIR)/usr/share/batocera/services/radio
	$(INSTALL) -Dm755 $(BR2_EXTERNAL_BATOCERA_PATH)/package/batocera/utils/batocera-musicd/musicd-service \
	    $(TARGET_DIR)/usr/share/batocera/services/plex
	$(INSTALL) -Dm755 $(BR2_EXTERNAL_BATOCERA_PATH)/package/batocera/utils/batocera-musicd/musicd-service \
	    $(TARGET_DIR)/usr/share/batocera/services/jellyfin
	$(INSTALL) -Dm755 $(BR2_EXTERNAL_BATOCERA_PATH)/package/batocera/utils/batocera-musicd/musicd-service \
	    $(TARGET_DIR)/usr/share/batocera/services/audius
endef

$(eval $(generic-package))
