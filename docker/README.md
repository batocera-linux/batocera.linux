# Batocera Docker build image

Run the Make targets from the root of the checkout.

## Day-to-day builds

For Docker builds, use the usual board targets, such as `make x86_64-build`. Make uses the
published build image selected by `DOCKER_LATEST_TAG` in
`docker/docker.mk` and pulls it on demand. After a `git pull` brings in a
new default tag, the next board build downloads it if it is missing locally.

## Local configuration

The default image repository is `batoceralinux/batocera.linux-build`. To use a
personal or test repository, set the namespace in `batocera.mk` at the root of
the checkout.

```make
DOCKER_REPO := your-dockerhub-namespace
```

Set `DOCKER_IMAGE_NAME` in the same file if the repository uses a different
image name. Set `DOCKER_IMAGE_TAG` there to select a specific published tag,
or leave it unset to follow the checked-in default. `DOCKER_PLATFORM` controls
the platforms built by the publish target and defaults to `linux/amd64,linux/arm64`.

## Build and test a local image

1. Run `make build-docker-image` after changing `docker/Dockerfile`.
   Buildx reuses cached layers and loads the result under a tag based on the
   checkout path. Each checkout has its own tag, which stays the same after
   a `git pull`.
2. Run a normal board target, such as `make x86_64-shell` or
   `make x86_64-build`, to test it. A successful local image build selects it
   for this checkout. Repeat the build target after further Dockerfile changes.
3. Run `make pull-docker-image` to return to the configured published image.
   This explicitly pulls the configured tag even if it is cached, so it can
   pick up an image republished under the same date tag. Make clears the local
   selection only after the pull succeeds.

## Publish an image

1. Test the local image and sign in to the destination registry with push
   access. Set the destination in `batocera.mk` when using a test repository.
2. Run `make publish-docker-image`. It builds the configured platforms and
   pushes both `:latest` and a UTC date tag in `YYYYMMDD` format. The local
   test image stays selected.
3. For a project release, publish to the default repository before updating
   `DOCKER_LATEST_TAG` to the published date in `docker/docker.mk`.
   Commit the tag update so other developers pick it up automatically.
4. To verify the published image in your own checkout, select its date in
   `batocera.mk` if needed, run `make pull-docker-image`, and test a board
   target again.

## Clean up

| Command                         | What it does                                                                                                        |
| ------------------------------- | ------------------------------------------------------------------------------------------------------------------- |
| `make clean-docker-image`       | Removes the configured published tag from the local Docker store. A build that selects that tag will pull it again. |
| `make clean-docker-build-image` | Removes this checkout's local image tag and clears its local image selection.                                       |
| `make clean-docker-build-cache` | Prunes unused cache from `batocera-builder`. The cache is shared by checkouts that use that builder.                |
