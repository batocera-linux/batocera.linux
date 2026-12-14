################################################################################
#
# libretro-mame
#
################################################################################

LIBRETRO_MAME_VERSION = lrmame0289
LIBRETRO_MAME_SITE = $(call github,libretro,mame,$(LIBRETRO_MAME_VERSION))
LIBRETRO_MAME_LICENSE = MAME

LIBRETRO_MAME_DEPENDENCIES = alsa-lib retroarch host-python3 batocera-launch-libretro-mame

$(eval $(call register,mame.libretro.core.yml))
$(eval $(call register-if-kconfig,BR2_PACKAGE_BATOCERA_TARGET_X86_64_ANY,sega-arcade.mame.libretro.core.yml))

# Limit number of jobs not to eat too much RAM....
total_memory_kb := $(shell grep MemTotal /proc/meminfo | awk '{print $$2}')
memory_based_jobs := $(shell echo $$(( $(total_memory_kb) / 1024 / 1024 / 2 + 1)))
cpu_threads := $(shell nproc)
jobs := $(shell echo $$(( $(memory_based_jobs) < $(cpu_threads) ? $(memory_based_jobs) : $(cpu_threads) )))
LIBRETRO_MAME_JOBS := $(jobs)

# Determine the correct make target based on architecture
# Default to 'linux' for non-x86 architectures to avoid the -m64 flag issue
LIBRETRO_MAME_ARCH = linux

ifeq ($(BR2_x86_64),y)
    LIBRETRO_MAME_EXTRA_ARGS += PTR64=1 LIBRETRO_CPU=x86_64 PLATFORM=x86
    LIBRETRO_MAME_ARCH = linux_x64
else ifeq ($(BR2_i386),y)
    LIBRETRO_MAME_EXTRA_ARGS += PTR64=0 LIBRETRO_CPU=x86 PLATFORM=x86
    LIBRETRO_MAME_ARCH = linux_x86
else ifeq ($(BR2_RISCV_64),y)
    LIBRETRO_MAME_EXTRA_ARGS += PTR64=1 LIBRETRO_CPU=riscv64 PLATFORM=riscv64
else ifeq ($(BR2_riscv),y)
    LIBRETRO_MAME_EXTRA_ARGS += PTR64=0 LIBRETRO_CPU=riscv PLATFORM=riscv
else ifeq ($(BR2_arm),y)
    LIBRETRO_MAME_EXTRA_ARGS += PTR64=0 LIBRETRO_CPU=arm PLATFORM=arm NOASM=1
# the binary outgrows the default short PLT entries
    LIBRETRO_MAME_ARCHOPTS += -Wl,--long-plt
else ifeq ($(BR2_aarch64),y)
    LIBRETRO_MAME_EXTRA_ARGS += PTR64=1 LIBRETRO_CPU=arm64 PLATFORM=arm64
    LIBRETRO_MAME_ARCHOPTS += -D__aarch64__
endif

ifeq ($(BR2_ENABLE_DEBUG),y)
    LIBRETRO_MAME_EXTRA_ARGS += SYMBOLS=1 OPTIMIZE=0
endif

define LIBRETRO_MAME_INSTALL_STAGING_CMDS
    $(INSTALL) -D $(@D)/mame_libretro.so \
        $(STAGING_DIR)/usr/lib/libretro/mame_libretro.so
    mkdir -p $(STAGING_DIR)/usr/share/lr-mame/hash
    cp -R $(@D)/hash $(STAGING_DIR)/usr/share/lr-mame
    mkdir -p $(TARGET_DIR)/usr/share/mame
    cp $(BR2_EXTERNAL_BATOCERA_PATH)/package/batocera/emulators/mame/blank.fmtowns \
        $(TARGET_DIR)/usr/share/mame/blank.fmtowns
endef

define LIBRETRO_MAME_BUILD_CMDS
    $(MAKE) -j$(LIBRETRO_MAME_JOBS) -l$(LIBRETRO_MAME_JOBS) -C $(@D)/ \
        $(LIBRETRO_MAME_ARCH) OPENMP=1 REGENIE=1 VERBOSE=1 NOWERROR=1 \
		PYTHON_EXECUTABLE=python3 CONFIG=libretro LIBRETRO_OS="unix" \
		ARCH="" PROJECT="" ARCHOPTS="$(LIBRETRO_MAME_ARCHOPTS)" \
        OVERRIDE_CC="$(TARGET_CC)" OVERRIDE_CXX="$(TARGET_CXX)" \
        OVERRIDE_LD="$(TARGET_CXX)" RANLIB="$(TARGET_RANLIB)" \
		AR="$(TARGET_AR)" $(LIBRETRO_MAME_EXTRA_ARGS) \
		CROSS_BUILD=1 TARGET="mame" SUBTARGET="mame" RETRO=1 \
		OSD="retro" DEBUG=0
endef

define LIBRETRO_MAME_INSTALL_TARGET_CMDS
    $(INSTALL) -D $(@D)/mame_libretro.so \
        $(TARGET_DIR)/usr/lib/libretro/mame_libretro.so
    mkdir -p $(TARGET_DIR)/usr/share/lr-mame/hash
    cp -R $(@D)/hash $(TARGET_DIR)/usr/share/lr-mame

    mkdir -p $(TARGET_DIR)/usr/share/mame
    cp $(BR2_EXTERNAL_BATOCERA_PATH)/package/batocera/emulators/mame/blank.fmtowns \
        $(TARGET_DIR)/usr/share/mame/blank.fmtowns

    # Copy coin drop and coin limit plugins
    mkdir -p $(TARGET_DIR)/usr/bin/mame/
    cp -R -u $(@D)/plugins $(TARGET_DIR)/usr/bin/mame/
    cp -R -u $(BR2_EXTERNAL_BATOCERA_PATH)/package/batocera/emulators/mame/coindrop \
        $(BR2_EXTERNAL_BATOCERA_PATH)/package/batocera/emulators/mame/coinlimit \
        $(TARGET_DIR)/usr/bin/mame/plugins
endef

$(eval $(generic-package))
$(eval $(emulator-info-package))
