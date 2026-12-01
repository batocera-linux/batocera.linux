################################################################################
#
# uboot-amlogic-s4t7
#
################################################################################

# Branch: khadas-vims-v2019.01-mainline, Commit date: Mar 25, 2026 (please update when updating commit ref)
UBOOT_AMLOGIC_S4T7_VERSION = a7b06ca0498f2da0faf14e75148b5075c84d7381
UBOOT_AMLOGIC_S4T7_SITE = "https://github.com/khadas/u-boot.git"
UBOOT_AMLOGIC_S4T7_SITE_METHOD = git

UBOOT_AMLOGIC_S4T7_BOARDS = kvim4

UBOOT_AMLOGIC_S4T7_INSTALL_IMAGES = YES
UBOOT_AMLOGIC_S4T7_INSTALL_TARGET = NO

# U-Boot and FIP use the bare-metal toolchains listed below.
UBOOT_AMLOGIC_S4T7_ADD_TOOLCHAIN_DEPENDENCY = NO

UBOOT_AMLOGIC_S4T7_DEPENDENCIES = \
	host-bison \
	host-flex \
	host-openssl \
	host-toolchain-optional-linaro-aarch64-elf \
	host-toolchain-optional-xpack-riscv-none-embed \
	host-xxd \
	host-zip

UBOOT_AMLOGIC_S4T7_LICENSE = GPL-2.0+

define UBOOT_AMLOGIC_S4T7_BUILD_CMDS
	set -e; \
	cd "$(@D)"; \
	export PATH="$(TOOLCHAIN_OPTIONAL_LINARO_AARCH64_ELF_INSTALL_DIR)/bin:$(TOOLCHAIN_OPTIONAL_XPACK_RISCV_NONE_EMBED_INSTALL_DIR)/bin:$(HOST_DIR)/bin:$(HOST_DIR)/sbin:$$PATH"; \
	export CROSS_COMPILE=aarch64-elf-; \
	for board in $(UBOOT_AMLOGIC_S4T7_BOARDS); do \
		echo "Building U-Boot for $$board"; \
		rm -rf fip/_tmp "staging/$$board"; \
		bash fip/mk_script.sh "$$board" "$$PWD"; \
		test -s fip/_tmp/u-boot.bin.sd.bin.signed; \
		$(INSTALL) -D -m 0644 fip/_tmp/u-boot.bin.sd.bin.signed \
			"staging/$$board/u-boot.bin.sd.bin.signed"; \
	done
endef

define UBOOT_AMLOGIC_S4T7_INSTALL_IMAGES_CMDS
	set -e; \
	for board in $(UBOOT_AMLOGIC_S4T7_BOARDS); do \
		$(INSTALL) -D -m 0644 "$(@D)/staging/$$board/u-boot.bin.sd.bin.signed" \
			"$(BINARIES_DIR)/uboot-amlogic-s4t7/$$board/u-boot.bin.sd.bin.signed"; \
	done
endef

$(eval $(generic-package))
