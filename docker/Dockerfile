FROM gcr.io/distroless/static@sha256:4c2cd1dee442c9a99924a378c7c126fac8fef14771579ef567c3f2bdd7a5122a AS bootstrap_certs
FROM ubuntu:resolute-20261123@sha256:a8417def3fc37c2d8cf513fe69ef871d415a45a27847779fae461c5047710edd

# Copy the CA certificates from the distroless image to the resolute image so that apt
# can use them to download packages.
COPY --from=bootstrap_certs /etc/ssl/certs/ca-certificates.crt \
    /tmp/ca-certificates.crt

SHELL ["/bin/bash", "-ec"]

# Architecture to build for
ARG TARGETPLATFORM

ARG DEBIAN_FRONTEND=noninteractive
ARG APT_SNAPSHOT=20261215T000000Z

# This first RUN is separated from the second one because it
# shouldn't change often, and we want to cache it as much as
# possible. The second may change more often, and we don't
# want to invalidate the cache of the first one when that
# happens.
RUN <<EOF
# Use a snapshot of the Ubuntu archive to avoid packages being updated and breaking builds
sed -i "/^Components:/a Snapshot: ${APT_SNAPSHOT}" /etc/apt/sources.list.d/ubuntu.sources

# Pin the snapshot so that it is preferred over the regular Ubuntu archive
printf '%s\n' \
    'Package: *' \
    'Pin: origin snapshot.ubuntu.com' \
    'Pin-Priority: 1001' \
    > /etc/apt/preferences.d/ubuntu-snapshot

if [ "$TARGETPLATFORM" = "linux/amd64" ]; then
    dpkg --add-architecture i386
fi

# Tell apt to use the CA certificates from the distroless image,
# since the resolute image doesn't have them installed yet.
printf '%s\n' \
    'Acquire::https::CAInfo "/tmp/ca-certificates.crt";' \
    > /etc/apt/apt.conf.d/99bootstrap-ca

apt-get update --error-on=any
apt-get install -y --no-install-recommends ca-certificates

# Now that we have the ca-certificates package from the snapshot,
# we can remove the bootstrap config file and cert files so that apt
# uses the CA certificates from the package instead of the distroless image.
rm -f /tmp/ca-certificates.crt /etc/apt/apt.conf.d/99bootstrap-ca

# Use --with-new-pkgs to allow installing new packages that are dependencies of upgraded packages.
apt-get upgrade -y --with-new-pkgs
EOF

RUN <<EOF
PACKAGES=(
    "bc"
    "bison"
    "build-essential"
    "cpio"
    "curl"
    "file"
    "flex"
    "gettext"  # buildstats.sh
    "git"
    "gosu"  # entry-point.sh
    "graphviz"
    "libcrypt-dev"
    "libncurses6"
    "libncurses-dev"
    "libssl-dev"  # cmake build
    "locales"
    "lzip"
    "mercurial"
    "openjdk-17-jdk-headless"  # use for kodi
    "python3"
    "rsync"
    "subversion"
    "wget"
    "unzip"
    "mktorrent"
)

if [ "$TARGETPLATFORM" = "linux/amd64" ]; then
    PACKAGES+=(
        "gcc-multilib"  # cross-compilation of 32-bit x86 builds on 64-bit host
        "g++-multilib"  # cross-compilation of 32-bit x86 builds on 64-bit host
        "libc6:i386"
        "libncurses6:i386"
        "libstdc++6:i386"
    )
else
    PACKAGES+=(
        "gcc-mingw-w64-x86-64-win32"  # wine
    )
fi

apt-get install -y --no-install-recommends -o APT::Immediate-Configure=0 "${PACKAGES[@]}"
apt-get clean
rm -rf /var/lib/apt/lists/*

# Set locale
sed -i -e 's/# en_US.UTF-8 UTF-8/en_US.UTF-8 UTF-8/' /etc/locale.gen
locale-gen

# Use bash instead of dash as default shell
echo 'dash dash/sh boolean false' | debconf-set-selections
dpkg-reconfigure dash

# Buildroot rejects uutils install 0.8.0 (uutils/coreutils#12166)
update-alternatives --install /usr/bin/install install /usr/bin/gnuinstall 100

# Create this so the ccache directory gets mounted here
mkdir -p /home/batocera
EOF

ENV LANG=en_US.UTF-8 \
    LANGUAGE=en_US:en \
    LC_ALL=en_US.UTF-8 \
    TZ=Europe/Paris

WORKDIR /build

COPY --chmod=0755 entry-point.sh /opt/entry-point.sh
ENTRYPOINT ["/opt/entry-point.sh"]
CMD ["/bin/bash"]
