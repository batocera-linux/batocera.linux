################################################################################
#
# sky1-firmware
#
################################################################################

SKY1_FIRMWARE_VERSION = dd81690747ddb092bcc2a221daa0f8f679ee4bc4
SKY1_FIRMWARE_SITE = $(call github,Sky1-Linux,sky1-firmware,$(SKY1_FIRMWARE_VERSION))
SKY1_FIRMWARE_LICENSE = Proprietary
SKY1_FIRMWARE_LICENSE_FILES = README.md

define SKY1_FIRMWARE_INSTALL_TARGET_CMDS
	mkdir -p $(TARGET_DIR)/lib/firmware $(TARGET_DIR)/usr/share/alsa/ucm2/conf.d/cix_sky1
	cp $(@D)/firmware/*.fwb $(@D)/firmware/dsp_fw.bin $(TARGET_DIR)/lib/firmware/
	cp $(@D)/ucm2/cix_sky1/*.conf $(TARGET_DIR)/usr/share/alsa/ucm2/conf.d/cix_sky1/
endef

$(eval $(generic-package))
