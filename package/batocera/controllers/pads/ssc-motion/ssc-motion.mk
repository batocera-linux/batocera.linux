################################################################################
#
# ssc-motion
#
################################################################################

SSC_MOTION_VERSION = 1
SSC_MOTION_SOURCE =
SSC_MOTION_LICENSE = LGPL-3.0+

define SSC_MOTION_BUILD_CMDS
	$(TARGET_CC) $(TARGET_CFLAGS) $(TARGET_LDFLAGS) \
		$(SSC_MOTION_PKGDIR)/ssc-motion.c -o $(@D)/ssc-motion -lm
endef

define SSC_MOTION_INSTALL_TARGET_CMDS
	$(INSTALL) -D -m 0755 $(@D)/ssc-motion $(TARGET_DIR)/usr/bin/ssc-motion
	$(INSTALL) -D -m 0755 $(SSC_MOTION_PKGDIR)/batocera-gyro $(TARGET_DIR)/usr/bin/batocera-gyro
	$(INSTALL) -D -m 0755 $(SSC_MOTION_PKGDIR)/S30ssc-motion \
		$(TARGET_DIR)/etc/init.d/S30ssc-motion
	$(INSTALL) -D -m 0755 $(SSC_MOTION_PKGDIR)/10ssc-motion \
		$(TARGET_DIR)/etc/pm/sleep.d/10ssc-motion
endef

$(eval $(generic-package))
