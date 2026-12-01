################################################################################
#
# toolchain-optional-linaro-aarch64-elf
#
################################################################################

TOOLCHAIN_OPTIONAL_LINARO_AARCH64_ELF_VERSION = 7.3.1-2018.05
TOOLCHAIN_OPTIONAL_LINARO_AARCH64_ELF_SOURCE = \
    gcc-linaro-$(TOOLCHAIN_OPTIONAL_LINARO_AARCH64_ELF_VERSION)-x86_64_aarch64-elf.tar.xz
TOOLCHAIN_OPTIONAL_LINARO_AARCH64_ELF_SITE = https://dl.armbian.com/_toolchain

TOOLCHAIN_OPTIONAL_LINARO_AARCH64_ELF_INSTALL_DIR = \
    $(HOST_DIR)/lib/gcc-linaro-$(TOOLCHAIN_OPTIONAL_LINARO_AARCH64_ELF_VERSION)-x86_64_aarch64-elf

define HOST_TOOLCHAIN_OPTIONAL_LINARO_AARCH64_ELF_INSTALL_CMDS
	mkdir -p $(TOOLCHAIN_OPTIONAL_LINARO_AARCH64_ELF_INSTALL_DIR)
	cp -a $(@D)/* $(TOOLCHAIN_OPTIONAL_LINARO_AARCH64_ELF_INSTALL_DIR)/
endef

$(eval $(host-generic-package))
