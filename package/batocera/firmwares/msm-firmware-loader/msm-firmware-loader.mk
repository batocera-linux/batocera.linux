################################################################################
#
# msm-firmware-loader
#
################################################################################

MSM_FIRMWARE_LOADER_VERSION = 1.9.0
MSM_FIRMWARE_LOADER_SITE = https://gitlab.nura.eco/nura/msm-firmware-loader/-/archive/$(MSM_FIRMWARE_LOADER_VERSION)
MSM_FIRMWARE_LOADER_SOURCE = msm-firmware-loader-$(MSM_FIRMWARE_LOADER_VERSION).tar.gz
MSM_FIRMWARE_LOADER_LICENSE = MIT
MSM_FIRMWARE_LOADER_LICENSE_FILES = LICENSE

define MSM_FIRMWARE_LOADER_INSTALL_TARGET_CMDS
	$(INSTALL) -D -m 0755 $(@D)/msm-firmware-loader.sh \
		$(TARGET_DIR)/usr/bin/msm-firmware-loader.sh
	$(INSTALL) -D -m 0755 $(MSM_FIRMWARE_LOADER_PKGDIR)/S04msm-firmware-loader \
		$(TARGET_DIR)/etc/init.d/S04msm-firmware-loader
endef

$(eval $(generic-package))
