################################################################################
#
# nv2a-vsh-cpu
#
################################################################################
# Version: Commits on Mar 3, 2025
NV2A_VSH_CPU_VERSION = 1115255708c10c4841b65dcd2223262e7a316598
NV2A_VSH_CPU_SITE = $(call github,xemu-project,nv2a_vsh_cpu,$(NV2A_VSH_CPU_VERSION))
NV2A_VSH_CPU_LICENSE = Unlicense
NV2A_VSH_CPU_LICENSE_FILES = LICENSE
NV2A_VSH_CPU_INSTALL_STAGING = YES
NV2A_VSH_CPU_INSTALL_TARGET = NO
NV2A_VSH_CPU_SUPPORTS_IN_SOURCE_BUILD = NO

NV2A_VSH_CPU_CONF_OPTS += -DCMAKE_BUILD_TYPE=Release
NV2A_VSH_CPU_CONF_OPTS += -DCMAKE_POSITION_INDEPENDENT_CODE=ON
NV2A_VSH_CPU_CONF_OPTS += -DBUILD_SHARED_LIBS=OFF
NV2A_VSH_CPU_CONF_OPTS += -Dnv2a_vsh_cpu_UNIT_TEST=OFF

# no install rules upstream
define NV2A_VSH_CPU_INSTALL_STAGING_CMDS
	mkdir -p $(STAGING_DIR)/usr/include/nv2a_vsh_cpu
	$(INSTALL) -m 0644 $(@D)/src/*.h $(STAGING_DIR)/usr/include/nv2a_vsh_cpu/
	$(INSTALL) -m 0644 $(@D)/buildroot-build/*.a $(STAGING_DIR)/usr/lib/
endef

$(eval $(cmake-package))
