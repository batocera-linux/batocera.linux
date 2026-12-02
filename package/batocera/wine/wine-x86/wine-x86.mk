################################################################################
#
# wine-x86
#
################################################################################

WINE_X86_VERSION = $(BATOCERA_SYSTEM_VERSION)
WINE_X86_SOURCE = wine-x86-$(WINE_X86_VERSION).tar.lzma
WINE_X86_SITE = \
    https://github.com/batocera-linux/wine-x86/releases/download/$(WINE_X86_VERSION)

define WINE_X86_EXTRACT_CMDS
	mkdir -p $(@D)/target && cd $(@D)/target && \
	    tar xf $(DL_DIR)/$(WINE_X86_DL_SUBDIR)/$(WINE_X86_SOURCE)
endef

ifeq ($(BR2_aarch64),y)
# box64 runs gaelco-loader with the native libraries it wraps, so only the
# loader and the 32-bit libraries it cannot wrap are installed
WINE_X86_LIBS = libchdr.so.0 libglut.so.3 libICE.so.6 libSM.so.6 libXau.so.6 \
	libXdmcp.so.6 libXmu.so.6 libXt.so.6 libz.so.1

define WINE_X86_INSTALL_TARGET_CMDS
	mkdir -p $(TARGET_DIR)/usr/bin/gaelco-loader $(TARGET_DIR)/lib32
	cp -fv $(@D)/target/usr/bin/gaelco-loader/* $(TARGET_DIR)/usr/bin/gaelco-loader/
	cp -fLv $(addprefix $(@D)/target/lib32/,$(WINE_X86_LIBS)) $(TARGET_DIR)/lib32/
endef

WINE_X86_BIN_ARCH_EXCLUDE = /lib32 /usr/bin/gaelco-loader
else
define WINE_X86_INSTALL_TARGET_CMDS
	cp -prf $(@D)/target/* $(TARGET_DIR)
endef
endif

$(eval $(generic-package))
