#!/bin/bash

HOST_DIR=$1
BOARD_DIR=$2
IMAGES_DIR=$3

# Download U-Boot mainline
if test -e ${BR2_DL_DIR}/uboot/u-boot-2023.01.tar.bz2
then
    cp ${BR2_DL_DIR}/uboot/u-boot-2023.01.tar.bz2 .
else
    wget "https://git.u-boot-project.org/u-boot/u-boot/-/releases/v2023.01/downloads/u-boot-2023.01.tar.bz2"
fi

tar xf u-boot-2023.01.tar.bz2
cd u-boot-2023.01

# Apply patches
PATCHES="${BR2_EXTERNAL_BATOCERA_PATH}/board/batocera/amlogic/s905gen3/patches/uboot/*.patch"
for patch in $PATCHES
do
echo "Applying patch: $patch"
patch -p1 < $patch
done

# Make config
make khadas-vim3l_defconfig

# Build it
ARCH=aarch64 CROSS_COMPILE="${HOST_DIR}/bin/aarch64-buildroot-linux-gnu-" make -j$(nproc)
mkdir -p ../../uboot-vim3l

# Copy u-boot.bin as u-boot.raw for chainloading
cp u-boot.bin ../../uboot-vim3l/u-boot.raw

# Clone LibreElec Amlogic FIP
git clone --depth 1 https://github.com/LibreELEC/amlogic-boot-fip

# Build with FIP package and put to appropriate place
cd amlogic-boot-fip && ./build-fip.sh khadas-vim3l ../u-boot.bin ../../../uboot-vim3l/
