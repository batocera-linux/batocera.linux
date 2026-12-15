################################################################################
#
# xemu-chihiro
#
################################################################################

XEMU_CHIHIRO_VERSION = 98fbd75dd0f3088a4988abc1698feb37b844a41a
XEMU_CHIHIRO_SITE = https://github.com/Tovarichtch/xemu.git
XEMU_CHIHIRO_SITE_METHOD = git
XEMU_CHIHIRO_GIT_SUBMODULES = YES
XEMU_CHIHIRO_LICENSE = GPLv2
XEMU_CHIHIRO_EMULATOR_INFO = xemu-chihiro.emulator.yml
XEMU_CHIHIRO_DEPENDENCIES = python3 bzip2 pixman zlib slirp sdl3 libgbm libopenssl
XEMU_CHIHIRO_DEPENDENCIES += libpcap libsamplerate gmp libgtk3 xlib_libX11 keyutils
XEMU_CHIHIRO_DEPENDENCIES += host-libcurl libcurl json-for-modern-cpp
XEMU_CHIHIRO_DEPENDENCIES += $(BR2_CMAKE_HOST_DEPENDENCY)

XEMU_CHIHIRO_CONF_ENV += PATH="/x86_64/host/x86_64-buildroot-linux-gnu/sysroot/usr/bin:$$PATH"

XEMU_CHIHIRO_CONF_OPTS += --target-list=i386-softmmu
XEMU_CHIHIRO_CONF_OPTS += --cross-prefix="$(STAGING_DIR)"
XEMU_CHIHIRO_CONF_OPTS += --extra-cflags="-DXBOX=1 -O3 -Wno-error=redundant-decls -Wno-error=unused-but-set-variable"
XEMU_CHIHIRO_CONF_OPTS += --extra-ldflags=""
XEMU_CHIHIRO_CONF_OPTS += --enable-sdl
XEMU_CHIHIRO_CONF_OPTS += --enable-opengl
XEMU_CHIHIRO_CONF_OPTS += --enable-trace-backends="nop"
XEMU_CHIHIRO_CONF_OPTS += --disable-kvm
XEMU_CHIHIRO_CONF_OPTS += --disable-xen
XEMU_CHIHIRO_CONF_OPTS += --disable-werror
XEMU_CHIHIRO_CONF_OPTS += --disable-curl
XEMU_CHIHIRO_CONF_OPTS += --disable-vnc
XEMU_CHIHIRO_CONF_OPTS += --disable-vnc-sasl
XEMU_CHIHIRO_CONF_OPTS += --disable-docs
XEMU_CHIHIRO_CONF_OPTS += --disable-tools
XEMU_CHIHIRO_CONF_OPTS += --disable-guest-agent
XEMU_CHIHIRO_CONF_OPTS += --disable-tpm
XEMU_CHIHIRO_CONF_OPTS += --disable-rdma
XEMU_CHIHIRO_CONF_OPTS += --disable-replication
XEMU_CHIHIRO_CONF_OPTS += --disable-capstone
XEMU_CHIHIRO_CONF_OPTS += --disable-libiscsi
XEMU_CHIHIRO_CONF_OPTS += --disable-spice
XEMU_CHIHIRO_CONF_OPTS += --disable-user
XEMU_CHIHIRO_CONF_OPTS += --disable-stack-protector
XEMU_CHIHIRO_CONF_OPTS += --disable-glusterfs
XEMU_CHIHIRO_CONF_OPTS += --disable-curses
XEMU_CHIHIRO_CONF_OPTS += --disable-gnutls
XEMU_CHIHIRO_CONF_OPTS += --disable-nettle
XEMU_CHIHIRO_CONF_OPTS += --disable-gcrypt
XEMU_CHIHIRO_CONF_OPTS += --disable-crypto-afalg
XEMU_CHIHIRO_CONF_OPTS += --disable-virglrenderer
XEMU_CHIHIRO_CONF_OPTS += --disable-vhost-net
XEMU_CHIHIRO_CONF_OPTS += --disable-vhost-crypto
XEMU_CHIHIRO_CONF_OPTS += --disable-vhost-user
XEMU_CHIHIRO_CONF_OPTS += --disable-virtfs
XEMU_CHIHIRO_CONF_OPTS += --disable-snappy
XEMU_CHIHIRO_CONF_OPTS += --disable-bzip2
XEMU_CHIHIRO_CONF_OPTS += --disable-vde
XEMU_CHIHIRO_CONF_OPTS += --disable-seccomp
XEMU_CHIHIRO_CONF_OPTS += --disable-numa
XEMU_CHIHIRO_CONF_OPTS += --disable-lzo
XEMU_CHIHIRO_CONF_OPTS += --disable-smartcard
XEMU_CHIHIRO_CONF_OPTS += --disable-usb-redir
XEMU_CHIHIRO_CONF_OPTS += --disable-bochs
XEMU_CHIHIRO_CONF_OPTS += --disable-cloop
XEMU_CHIHIRO_CONF_OPTS += --disable-dmg
XEMU_CHIHIRO_CONF_OPTS += --disable-vdi
XEMU_CHIHIRO_CONF_OPTS += --disable-vvfat
XEMU_CHIHIRO_CONF_OPTS += --disable-qcow1
XEMU_CHIHIRO_CONF_OPTS += --disable-qed
XEMU_CHIHIRO_CONF_OPTS += --disable-parallels
XEMU_CHIHIRO_CONF_OPTS += --disable-hvf
XEMU_CHIHIRO_CONF_OPTS += --disable-whpx
XEMU_CHIHIRO_CONF_OPTS += --with-default-devices
XEMU_CHIHIRO_CONF_OPTS += --disable-renderdoc
XEMU_CHIHIRO_CONF_OPTS += --enable-pixman

ifeq ($(BR2_x86_x86_64_v3),y)
XEMU_CHIHIRO_CONF_OPTS += --x86-version=3
endif

# meson needs cmake for the bundled glslang subproject
# give it buildroot's cmake toolchain so lookups stay in staging, not host
define XEMU_CHIHIRO_CONFIGURE_CMDS
	printf "[properties]\ncmake_toolchain_file = '%s'\ncmake_defaults = false\n" \
	    $(HOST_DIR)/share/buildroot/toolchainfile.cmake > $(@D)/configs/meson/linux.txt
	cd $(@D) && $(TARGET_CONFIGURE_OPTS) CMAKE=$(BR2_CMAKE) ./configure $(XEMU_CHIHIRO_CONF_OPTS)
endef

define XEMU_CHIHIRO_BUILD_CMDS
$(TARGET_CONFIGURE_OPTS) CXX="$(TARGET_CXX)" CC="$(TARGET_CC)" \
    CC_FOR_BUILD="$(TARGET_CC)" GCC_FOR_BUILD="$(TARGET_CC)" \
	CXX_FOR_BUILD="$(TARGET_CXX)" LD_FOR_BUILD="$(TARGET_LD)" \
	CROSS_COMPILE="$(STAGING_DIR)/usr/bin/" \
    PREFIX="/x86_64/host/x86_64-buildroot-linux-gnu/sysroot/" \
    PKG_CONFIG="/x86_64/host/x86_64-buildroot-linux-gnu/sysroot/usr/bin/pkg-config" \
	$(MAKE) -C $(@D)
endef

define XEMU_CHIHIRO_INSTALL_TARGET_CMDS
	cp $(@D)/build/qemu-system-i386 $(TARGET_DIR)/usr/bin/xemu-chihiro
	mkdir -p $(TARGET_DIR)/usr/share/xemu-chihiro/data
	cp $(@D)/data/* $(TARGET_DIR)/usr/share/xemu-chihiro/data/
	mkdir -p $(TARGET_DIR)/usr/share/xemu-chihiro/crosshairs
	cp -f $(BR2_EXTERNAL_BATOCERA_PATH)/package/batocera/emulators/linuxloader/crosshairs/*.png \
	    $(TARGET_DIR)/usr/share/xemu-chihiro/crosshairs/
endef

define XEMU_CHIHIRO_VERSION_DETAILS
    $(BR2_GIT) -C $(XEMU_CHIHIRO_DL_DIR)/git rev-parse HEAD 2>/dev/null | tr -d '\n' > $(@D)/XEMU_COMMIT
    $(BR2_GIT) -C $(XEMU_CHIHIRO_DL_DIR)/git symbolic-ref --short HEAD | cut -d'/' -f2- > $(@D)/XEMU_BRANCH
    $(BR2_GIT) -C $(XEMU_CHIHIRO_DL_DIR)/git describe --tags --match 'v*' | cut -c 2- | tr -d '\n' > $(@D)/XEMU_VERSION
endef

# details in the .wrap files
define XEMU_CHIHIRO_GET_SUBMODULES
    # imgui
    mkdir -p $(@D)/subprojects/imgui
    $(eval REVISION = $(shell grep -Po '(?<=^revision=).+' $(@D)/subprojects/imgui.wrap))
    $(HOST_DIR)/bin/curl -L -o $(@D)/imgui.tar.gz \
        https://github.com/xemu-project/imgui/archive/$(REVISION).tar.gz
    $(TAR) -xzf $(@D)/imgui.tar.gz --strip-components=1 -C $(@D)/subprojects/imgui
    rm -f $(@D)/imgui.tar.gz

	# implot
	mkdir -p $(@D)/subprojects/implot
    $(eval REVISION = $(shell grep -Po '(?<=^revision=).+' $(@D)/subprojects/implot.wrap))
	$(HOST_DIR)/bin/curl -L -o $(@D)/implot.tar.gz \
	    https://github.com/xemu-project/implot/archive/$(REVISION).tar.gz
	$(TAR) -xzf $(@D)/implot.tar.gz --strip-components=1 -C $(@D)/subprojects/implot
	rm -f $(@D)/implot.tar.gz

	# genconfig
	mkdir -p $(@D)/subprojects/genconfig
    $(eval REVISION = $(shell grep -Po '(?<=^revision=).+' $(@D)/subprojects/genconfig.wrap))
	$(HOST_DIR)/bin/curl -L -o $(@D)/genconfig.tar.gz \
	    https://github.com/mborgerson/genconfig/archive/$(REVISION).tar.gz
	$(TAR) -xzf $(@D)/genconfig.tar.gz --strip-components=1 -C $(@D)/subprojects/genconfig
	rm -f $(@D)/genconfig.tar.gz

    # tomlplusplus
	mkdir -p $(@D)/subprojects/tomlplusplus
    $(eval REVISION = $(shell grep -Po '(?<=^revision = ).+' $(@D)/subprojects/tomlplusplus.wrap))
	$(HOST_DIR)/bin/curl -L -o $(@D)/tomlplusplus.tar.gz \
	    https://github.com/marzer/tomlplusplus/archive/$(REVISION).tar.gz
	$(TAR) -xzf $(@D)/tomlplusplus.tar.gz --strip-components=1 -C $(@D)/subprojects/tomlplusplus
	rm -f $(@D)/tomlplusplus.tar.gz

	# glslang
	mkdir -p $(@D)/subprojects/glslang
    $(eval REVISION = $(shell grep -Po '(?<=^revision = ).+' $(@D)/subprojects/glslang.wrap))
	$(HOST_DIR)/bin/curl -L -o $(@D)/glslang.tar.gz \
	    https://github.com/KhronosGroup/glslang/archive/$(REVISION).tar.gz
	$(TAR) -xzf $(@D)/glslang.tar.gz --strip-components=1 -C $(@D)/subprojects/glslang
	rm -f $(@D)/glslang.tar.gz

	# volk
	mkdir -p $(@D)/subprojects/volk
    $(eval REVISION = $(shell grep -Po '(?<=^revision = ).+' $(@D)/subprojects/volk.wrap))
	$(HOST_DIR)/bin/curl -L -o $(@D)/volk.tar.gz \
	    https://github.com/zeux/volk/archive/$(REVISION).tar.gz
	$(TAR) -xzf $(@D)/volk.tar.gz --strip-components=1 -C $(@D)/subprojects/volk
	rm -f $(@D)/volk.tar.gz

	# SPIRV-Reflect
	mkdir -p $(@D)/subprojects/SPIRV-Reflect
    $(eval REVISION = $(shell grep -Po '(?<=^revision = ).+' $(@D)/subprojects/SPIRV-Reflect.wrap))
	$(HOST_DIR)/bin/curl -L -o $(@D)/SPIRV-Reflect.tar.gz \
	    https://github.com/KhronosGroup/SPIRV-Reflect/archive/$(REVISION).tar.gz
	$(TAR) -xzf $(@D)/SPIRV-Reflect.tar.gz --strip-components=1 -C $(@D)/subprojects/SPIRV-Reflect
	rm -f $(@D)/SPIRV-Reflect.tar.gz

	# VulkanMemoryAllocator
	mkdir -p $(@D)/subprojects/VulkanMemoryAllocator
    $(eval REVISION = $(shell grep -Po '(?<=^revision = ).+' $(@D)/subprojects/VulkanMemoryAllocator.wrap))
	$(HOST_DIR)/bin/curl -L -o $(@D)/VulkanMemoryAllocator.tar.gz \
	    https://github.com/GPUOpen-LibrariesAndSDKs/VulkanMemoryAllocator/archive/$(REVISION).tar.gz
	$(TAR) -xzf $(@D)/VulkanMemoryAllocator.tar.gz --strip-components=1 -C $(@D)/subprojects/VulkanMemoryAllocator
	rm -f $(@D)/VulkanMemoryAllocator.tar.gz

    # xxhash
	mkdir -p $(@D)/subprojects/xxHash-0.8.3
	$(HOST_DIR)/bin/curl -L -o $(@D)/xxhash.tar.gz \
	    http://github.com/mesonbuild/wrapdb/releases/download/xxhash_0.8.3-1/xxHash-0.8.3.tar.gz
	$(TAR) -xzf $(@D)/xxhash.tar.gz --strip-components=1 -C $(@D)/subprojects/xxHash-0.8.3
	rm -f $(@D)/xxhash.tar.gz

    # xxhash patch
	$(HOST_DIR)/bin/curl -L -o $(@D)/xxhash_0.8.3-1_patch.zip \
	    https://wrapdb.mesonbuild.com/v2/xxhash_0.8.3-1/get_patch
	$(UNZIP) -o $(@D)/xxhash_0.8.3-1_patch.zip -d $(@D)/subprojects
	rm -f $(@D)/xxhash_0.8.3-1_patch.zip

    # keycodemapdb - revision variation
	mkdir -p $(@D)/subprojects/keycodemapdb
    $(eval REVISION = $(shell grep -Po '(?<=^revision = ).+' $(@D)/subprojects/keycodemapdb.wrap))
    $(HOST_DIR)/bin/curl -L -o $(@D)/keycodemapdb.tar.gz \
	    https://gitlab.com/qemu-project/keycodemapdb/-/archive/$(REVISION)/$(REVISION).tar.gz
	$(TAR) -xzf $(@D)/keycodemapdb.tar.gz --strip-components=1 -C $(@D)/subprojects/keycodemapdb
	rm -f $(@D)/keycodemapdb.tar.gz

    # nv2a_vsh_cpu
	mkdir -p $(@D)/subprojects/nv2a_vsh_cpu
    $(eval REVISION = $(shell grep -Po '(?<=^revision=).+' $(@D)/subprojects/nv2a_vsh_cpu.wrap))
	$(HOST_DIR)/bin/curl -L -o $(@D)/nv2a_vsh_cpu.tar.gz \
	    https://github.com/xemu-project/nv2a_vsh_cpu/archive/$(REVISION).tar.gz
	$(TAR) -xzf $(@D)/nv2a_vsh_cpu.tar.gz --strip-components=1 -C $(@D)/subprojects/nv2a_vsh_cpu
	rm -f $(@D)/nv2a_vsh_cpu.tar.gz

    # berkeley-softfloat-3 - revision variation
	mkdir -p $(@D)/subprojects/berkeley-softfloat-3
    $(eval REVISION = $(shell grep -Po '(?<=^revision = ).+' $(@D)/subprojects/berkeley-softfloat-3.wrap))
	$(HOST_DIR)/bin/curl -L -o $(@D)/berkeley-softfloat-3.tar.gz \
	    https://gitlab.com/qemu-project/berkeley-softfloat-3/-/archive/$(REVISION)/$(REVISION).tar.gz
	$(TAR) -xzf $(@D)/berkeley-softfloat-3.tar.gz --strip-components=1 -C $(@D)/subprojects/berkeley-softfloat-3
	cp $(@D)/subprojects/packagefiles/berkeley-softfloat-3/* $(@D)/subprojects/berkeley-softfloat-3
	rm -f $(@D)/berkeley-softfloat-3.tar.gz

    # berkeley-testfloat-3 - revision variation
	mkdir -p $(@D)/subprojects/berkeley-testfloat-3
    $(eval REVISION = $(shell grep -Po '(?<=^revision = ).+' $(@D)/subprojects/berkeley-testfloat-3.wrap))
	$(HOST_DIR)/bin/curl -L -o $(@D)/berkeley-testfloat-3.tar.gz \
	    https://gitlab.com/qemu-project/berkeley-testfloat-3/-/archive/$(REVISION)/$(REVISION).tar.gz
	$(TAR) -xzf $(@D)/berkeley-testfloat-3.tar.gz --strip-components=1 -C $(@D)/subprojects/berkeley-testfloat-3
	cp $(@D)/subprojects/packagefiles/berkeley-testfloat-3/* $(@D)/subprojects/berkeley-testfloat-3
	rm -f $(@D)/berkeley-testfloat-3.tar.gz
endef

XEMU_CHIHIRO_PRE_CONFIGURE_HOOKS = XEMU_CHIHIRO_VERSION_DETAILS
XEMU_CHIHIRO_PRE_CONFIGURE_HOOKS += XEMU_CHIHIRO_GET_SUBMODULES

$(eval $(autotools-package))
$(eval $(emulator-info-package))
