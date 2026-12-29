DOCKER_LATEST_TAG := 20261216

DOCKER            ?= docker
DOCKER_OPTS       ?=
DOCKER_REPO       ?= batoceralinux
DOCKER_IMAGE_NAME ?= batocera.linux-build
DOCKER_IMAGE_TAG  ?= $(DOCKER_LATEST_TAG)
DOCKER_PLATFORM   ?= linux/amd64,linux/arm64

ifdef IMAGE_NAME
$(warning IMAGE_NAME will be removed in the future, please migrate to DOCKER_IMAGE_NAME)
DOCKER_IMAGE_NAME := $(IMAGE_NAME)
endif

ifndef DIRECT_BUILD
ifneq ($(findstring :,$(DOCKER_IMAGE_NAME)),)
$(error Do not put a tag in DOCKER_IMAGE_NAME; use DOCKER_IMAGE_TAG instead, e.g. DOCKER_IMAGE_TAG:=$(DOCKER_LATEST_TAG))
endif
endif

DOCKER_IMAGE_OVERRIDE = $(PROJECT_DIR)/.ba-docker-image-override
DOCKER_IMAGE_UNTAGGED = $(DOCKER_REPO)/$(DOCKER_IMAGE_NAME)
DOCKER_CHECKOUT_HASH = $(shell printf '%s' '$(PROJECT_DIR)' | git hash-object --stdin)
DOCKER_LOCAL_IMAGE = $(DOCKER_IMAGE_UNTAGGED):local-$(or $(DOCKER_CHECKOUT_HASH),$(error Could not hash checkout path))
DOCKER_IMAGE = $(shell cat '$(DOCKER_IMAGE_OVERRIDE)' 2>/dev/null || echo '$(DOCKER_IMAGE_UNTAGGED):$(DOCKER_IMAGE_TAG)')
DOCKER_IMAGE_AVAILABLE := $(if $(DIRECT_BUILD),,_ensure-docker-image)

ifndef BATCH_MODE
DOCKER_OPTS += -i
endif

ifdef DIRECT_BUILD
define RUN_DOCKER
	@$(error This is a direct build environment, cannot run Docker)
endef
else
UID  := $(shell id -u)
GID  := $(shell id -g)

define RUN_DOCKER
	$(DOCKER) run -t --init --rm \
		-v $(PROJECT_DIR):/build \
		-v $(DL_DIR):/build/buildroot/dl \
		-v $(OUTPUT_DIR)/$(1):/$(1) \
		-v $(CCACHE_DIR):/home/batocera/.buildroot-ccache \
		-w /$(1) \
		-e HOST_UID=$(UID) \
		-e HOST_GID=$(GID) \
		$(2) $(DOCKER_OPTS) \
		$(DOCKER_IMAGE)
endef
endif

define RUN_DOCKER_TARGET
	$(call RUN_DOCKER,$*)
endef

.PHONY: _check_docker
_check_docker:
ifdef DIRECT_BUILD
	$(error This is a direct build environment)
endif
	$(call REQUIRE,$(DOCKER))

define DOCKER_CHECK_BUILDER
if ! $(DOCKER) buildx inspect batocera-builder >/dev/null 2>&1 ; then \
	$(call MESSAGE,Creating docker builder 'batocera-builder'); \
	$(DOCKER) buildx create --name batocera-builder; \
fi
endef

define DOCKER_ECHO_ACTION_MESSAGE
$(call MESSAGE,$(DOCKER_ACTION_MESSAGE) docker image $(DOCKER_IMAGE))
endef

.PHONY: FORCE
$(DOCKER_IMAGE_OVERRIDE): FORCE | _check_docker
	@$(DOCKER_CHECK_BUILDER)
	@$(DOCKER_ECHO_ACTION_MESSAGE)
	@$(DOCKER) buildx build --builder batocera-builder \
			--progress=plain \
			--load -t $(DOCKER_IMAGE) $(PROJECT_DIR)/docker
	@printf '%s\n' '$(DOCKER_IMAGE)' > '$@'

.PHONY: _ensure-docker-image
_ensure-docker-image: DOCKER_ACTION_MESSAGE = Pulling
_ensure-docker-image: | _check_docker
	@if ! $(DOCKER) image inspect $(DOCKER_IMAGE) >/dev/null 2>&1; then \
		$(DOCKER_ECHO_ACTION_MESSAGE); \
		$(DOCKER) image pull $(DOCKER_IMAGE); \
	fi

.PHONY: pull-docker-image
pull-docker-image: DOCKER_ACTION_MESSAGE = Pulling
pull-docker-image: DOCKER_IMAGE = $(DOCKER_IMAGE_UNTAGGED):$(DOCKER_IMAGE_TAG)
pull-docker-image: | _check_docker
	@$(DOCKER_ECHO_ACTION_MESSAGE)
	@$(DOCKER) image pull '$(DOCKER_IMAGE)'
	@rm -f '$(DOCKER_IMAGE_OVERRIDE)'

.PHONY: build-docker-image
build-docker-image: DOCKER_ACTION_MESSAGE = Building
build-docker-image: DOCKER_IMAGE = $(DOCKER_LOCAL_IMAGE)
build-docker-image: $(DOCKER_IMAGE_OVERRIDE)

define DOCKER_REMOVE_IMAGE_IF_PRESENT
image='$(1)'; \
image_ids=$$($(DOCKER) image ls --quiet "$$image") || exit $$?; \
if [ -n "$$image_ids" ]; then \
	$(DOCKER) image rm "$$image"; \
fi
endef

.PHONY: clean-docker-image
clean-docker-image: | _check_docker
	@$(call MESSAGE,Removing docker image $(DOCKER_IMAGE_UNTAGGED):$(DOCKER_IMAGE_TAG))
	@$(call DOCKER_REMOVE_IMAGE_IF_PRESENT,$(DOCKER_IMAGE_UNTAGGED):$(DOCKER_IMAGE_TAG))

.PHONY: clean-docker-build-image
clean-docker-build-image: | _check_docker
	@$(call MESSAGE,Removing local docker build image $(DOCKER_LOCAL_IMAGE))
	@$(call DOCKER_REMOVE_IMAGE_IF_PRESENT,$(DOCKER_LOCAL_IMAGE))
	@rm -f '$(DOCKER_IMAGE_OVERRIDE)'

.PHONY: clean-docker-build-cache
clean-docker-build-cache: | _check_docker
	@$(DOCKER) buildx prune --builder batocera-builder --force

.PHONY: publish-docker-image
publish-docker-image: DOCKER_PUBLISH_DATE := $(shell TZ=UTC0 date '+%Y%m%d')
publish-docker-image: | _check_docker
	@$(DOCKER_CHECK_BUILDER)
	@$(call MESSAGE,Publishing docker image $(DOCKER_IMAGE_UNTAGGED))
	@$(DOCKER) buildx build --builder batocera-builder \
		--push --platform $(DOCKER_PLATFORM) \
		-t $(DOCKER_IMAGE_UNTAGGED):latest \
		-t $(DOCKER_IMAGE_UNTAGGED):$(DOCKER_PUBLISH_DATE) \
		'$(PROJECT_DIR)/docker'
	@$(call MESSAGE,Published! Update DOCKER_LATEST_TAG to $(DOCKER_PUBLISH_DATE) in docker/docker.mk, commit it, and run 'make pull-docker-image'.)
