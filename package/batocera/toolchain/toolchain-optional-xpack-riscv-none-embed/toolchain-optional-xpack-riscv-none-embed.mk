################################################################################
#
# toolchain-optional-xpack-riscv-none-embed
#
################################################################################

TOOLCHAIN_OPTIONAL_XPACK_RISCV_NONE_EMBED_VERSION = 8.3.0-1.2
TOOLCHAIN_OPTIONAL_XPACK_RISCV_NONE_EMBED_SOURCE = \
    xpack-riscv-none-embed-gcc-$(TOOLCHAIN_OPTIONAL_XPACK_RISCV_NONE_EMBED_VERSION)-linux-x64.tar.gz
TOOLCHAIN_OPTIONAL_XPACK_RISCV_NONE_EMBED_SITE = https://dl.armbian.com/_toolchain

TOOLCHAIN_OPTIONAL_XPACK_RISCV_NONE_EMBED_INSTALL_DIR = \
    $(HOST_DIR)/lib/xpack-riscv-none-embed-gcc-$(TOOLCHAIN_OPTIONAL_XPACK_RISCV_NONE_EMBED_VERSION)

define HOST_TOOLCHAIN_OPTIONAL_XPACK_RISCV_NONE_EMBED_INSTALL_CMDS
	mkdir -p $(TOOLCHAIN_OPTIONAL_XPACK_RISCV_NONE_EMBED_INSTALL_DIR)
	cp -a $(@D)/* $(TOOLCHAIN_OPTIONAL_XPACK_RISCV_NONE_EMBED_INSTALL_DIR)/
endef

$(eval $(host-generic-package))
