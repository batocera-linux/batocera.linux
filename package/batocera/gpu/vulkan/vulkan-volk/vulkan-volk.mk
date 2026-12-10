################################################################################
#
# vulkan-volk
#
################################################################################

VULKAN_VOLK_VERSION = 14a0f437cd0991f7615044b0664d2fc297e95363
VULKAN_VOLK_SITE = https://github.com/zeux/volk
VULKAN_VOLK_SITE_METHOD=git
VULKAN_VOLK_DEPENDENCIES = vulkan-headers
VULKAN_VOLK_INSTALL_STAGING = YES

VULKAN_VOLK_CONF_OPTS += -DCMAKE_BUILD_TYPE=Release -DVOLK_INSTALL=YES

$(eval $(cmake-package))
