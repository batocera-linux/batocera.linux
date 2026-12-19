################################################################################
#
# ikemen
#
################################################################################
IKEMEN_VERSION = v1.0.0
IKEMEN_SITE = $(call github,ikemen-engine,Ikemen-GO,$(IKEMEN_VERSION))
IKEMEN_LICENSE = MIT
IKEMEN_LICENSE_FILES = LICENCE.txt
IKEMEN_DEPENDENCIES = ffmpeg host-pkgconf libgtk3 libxmp mesa3d sdl2
IKEMEN_EMULATOR_INFO = ikemen.emulator.yml

IKEMEN_BUILD_TARGETS = src
IKEMEN_BIN_NAME = ikemen
IKEMEN_GO_ENV = GOEXPERIMENT=arenas
IKEMEN_LDFLAGS = -X main.Version=$(IKEMEN_VERSION)

$(eval $(golang-package))
$(eval $(emulator-info-package))
