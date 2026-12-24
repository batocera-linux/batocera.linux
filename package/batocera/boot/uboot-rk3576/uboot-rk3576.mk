################################################################################
#
# uboot-rk3576
#
################################################################################

UBOOT_RK3576_VERSION = 2026.10
UBOOT_RK3576_SITE = https://git.u-boot-project.org/u-boot/u-boot/-/releases/v$(UBOOT_RK3576_VERSION)/downloads
UBOOT_RK3576_SOURCE = u-boot-$(UBOOT_RK3576_VERSION).tar.bz2
UBOOT_RK3576_DL_SUBDIR = uboot
UBOOT_RK3576_LICENSE = GPL-2.0+
UBOOT_RK3576_LICENSE_FILES = Licenses/README
UBOOT_RK3576_INSTALL_IMAGES = YES

UBOOT_RK3576_DEPENDENCIES = host-batocera-rkbin host-pkgconf host-openssl host-bison host-flex
UBOOT_RK3576_DEPENDENCIES += host-python-setuptools host-dtc host-swig
UBOOT_RK3576_DEPENDENCIES += host-gnutls host-python-pyelftools

# Anbernic RG Vita Pro board DT (RK806 PMIC, for charge-only boot) and defconfig
define UBOOT_RK3576_COPY_BOARD_FILES
    cp -f $(UBOOT_RK3576_PKGDIR)/rk3576-anbernic-rg-vita-pro.dts \
        $(@D)/arch/arm/dts/rk3576-anbernic-rg-vita-pro.dts
    cp -f $(UBOOT_RK3576_PKGDIR)/rk3576-anbernic-rg-vita-pro-u-boot.dtsi \
        $(@D)/arch/arm/dts/rk3576-anbernic-rg-vita-pro-u-boot.dtsi
    cp -f $(UBOOT_RK3576_PKGDIR)/rk3576-anbernic-rg-vita-pro_defconfig \
        $(@D)/configs/rk3576-anbernic-rg-vita-pro_defconfig
endef
UBOOT_RK3576_POST_EXTRACT_HOOKS += UBOOT_RK3576_COPY_BOARD_FILES

UBOOT_RK3576_MAKE_OPTS = \
    CROSS_COMPILE="$(TARGET_CROSS)" \
    HOSTCC="$(HOSTCC)" \
    HOSTCFLAGS="$(HOST_CFLAGS)" \
    HOSTLDFLAGS="$(HOST_LDFLAGS)" \
    BL31=$(BATOCERA_RKBIN_DIR)/bin/rk35/rk3576_bl31_v1.24.elf \
    ROCKCHIP_TPL=$(BATOCERA_RKBIN_DIR)/bin/rk35/rk3576_ddr_lp4_2112MHz_lp5_2736MHz_v1.12.bin

define UBOOT_RK3576_CONFIGURE_CMDS
    # Based on generic-rk3576_defconfig, plus the Anbernic RG Vita Pro's own
    # DT (RK806 PMIC) and CONFIG_ROCKCHIP_RK8XX_DISABLE_BOOT_ON_POWERON
    $(TARGET_MAKE_ENV) $(MAKE) -C $(@D) $(UBOOT_RK3576_MAKE_OPTS) \
        rk3576-anbernic-rg-vita-pro_defconfig
    # Disable CONFIG_TOOLS_MKEFICAPSULE to bypass GnuTLS linker issues
    $(@D)/scripts/config --file $(@D)/.config --disable CONFIG_TOOLS_MKEFICAPSULE
    $(TARGET_MAKE_ENV) $(MAKE) -C $(@D) $(UBOOT_RK3576_MAKE_OPTS) olddefconfig
endef

define UBOOT_RK3576_BUILD_CMDS
    $(TARGET_MAKE_ENV) $(MAKE) -C $(@D) $(UBOOT_RK3576_MAKE_OPTS)
endef

define UBOOT_RK3576_INSTALL_IMAGES_CMDS
    mkdir -p $(BINARIES_DIR)/uboot-rk3576
    # u-boot-rockchip.bin contains both the idbloader.img and u-boot.itb
    $(INSTALL) -D -m 0644 $(@D)/u-boot-rockchip.bin \
        $(BINARIES_DIR)/uboot-rk3576/u-boot-rockchip.bin
endef

$(eval $(generic-package))
