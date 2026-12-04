################################################################################
#
# wave511-firmware
#
################################################################################
# Version: Commits on Jan 23, 2024
WAVE511_FIRMWARE_VERSION = 8c06ed2f3e5811f27537b9613891f0111364d2d1
WAVE511_FIRMWARE_SITE = \
    https://github.com/starfive-tech/buildroot/raw/$(WAVE511_FIRMWARE_VERSION)/package/starfive/wave511
WAVE511_FIRMWARE_SOURCE = wave511_dec_fw.bin
WAVE511_FIRMWARE_EXTRA_DOWNLOADS = \
    https://github.com/starfive-tech/soft_3rdpart/raw/b60da16be1b36453aa46599889c28310fd148fb8/wave511/firmware/LICENSE.txt
WAVE511_FIRMWARE_LICENSE = Chips&Media
WAVE511_FIRMWARE_LICENSE_FILES = LICENSE.txt

define WAVE511_FIRMWARE_EXTRACT_CMDS
	cp $(WAVE511_FIRMWARE_DL_DIR)/wave511_dec_fw.bin $(WAVE511_FIRMWARE_DL_DIR)/LICENSE.txt $(@D)/
endef

define WAVE511_FIRMWARE_INSTALL_TARGET_CMDS
	$(INSTALL) -D -m 0644 $(@D)/wave511_dec_fw.bin \
		$(TARGET_DIR)/lib/firmware/wave511_dec_fw.bin
endef

$(eval $(generic-package))
