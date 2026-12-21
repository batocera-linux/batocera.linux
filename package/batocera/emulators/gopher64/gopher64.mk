################################################################################
#
# gopher64
#
################################################################################
GOPHER64_VERSION = v1.2.6
GOPHER64_SITE = https://github.com/gopher64/gopher64
GOPHER64_SITE_METHOD = git
GOPHER64_LICENSE = GPLv3
GOPHER64_LICENSE_FILES = LICENSE
GOPHER64_GIT_SUBMODULES = YES
GOPHER64_DEPENDENCIES = host-clang host-lld host-pkgconf sdl3 sdl3_ttf
GOPHER64_EMULATOR_INFO = gopher64.emulator.yml

GOPHER64_CARGO_TARGET = $(subst -,_,$(RUSTC_TARGET_NAME))
GOPHER64_CARGO_ENV += \
	GIT_DESCRIBE="$(GOPHER64_VERSION)" \
	CC_$(GOPHER64_CARGO_TARGET)="$(HOST_DIR)/bin/clang" \
	CFLAGS_$(GOPHER64_CARGO_TARGET)="--target=$(GNU_TARGET_NAME)" \
	CXX_$(GOPHER64_CARGO_TARGET)="$(HOST_DIR)/bin/clang++" \
	CXXFLAGS_$(GOPHER64_CARGO_TARGET)="--target=$(GNU_TARGET_NAME)" \
	AR_$(GOPHER64_CARGO_TARGET)="$(HOST_DIR)/bin/llvm-ar" \
	LIBCLANG_PATH="$(HOST_DIR)/lib" \
	BINDGEN_EXTRA_CLANG_ARGS_$(GOPHER64_CARGO_TARGET)="--target=$(GNU_TARGET_NAME) \
		--sysroot=$(STAGING_DIR) --gcc-toolchain=$(HOST_DIR) \
		-resource-dir=$(HOST_DIR)/lib/clang/$(CLANG_VERSION_MAJOR)" \
	CARGO_TARGET_$(call UPPERCASE,$(RUSTC_TARGET_NAME))_RUSTFLAGS="-C link-arg=-fuse-ld=lld"

$(eval $(cargo-package))
$(eval $(emulator-info-package))
