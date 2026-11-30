#!/bin/bash

basicLdd() {
    LANG=C readelf -d "${1}" | grep -E "Shared library: " | sed -e s+"^.*Shared library: \[\([^]]*\)\]$"+"\1"+
}

findDeps() {
    local FILE=$1
    local OUTDIR=$2
    local DEP=
    local DEPDIR=

    # Skip useless libs
    if grep -q libndr "${FILE}"; then
        return 0
    fi
    if grep -q libnss "${FILE}"; then
        return 0
    fi
    if grep -q libsamba "${FILE}"; then
        return 0
    fi

    if ! basicLdd "${FILE}" |
    while read DEP
    do
        DEPDIR=$(findLibDir "${DEP}")
        if test -d "${DEPDIR}"
        then
            if test ! -e "${OUTDIR}/${DEP}"
            then
                if ! cpLib "${DEPDIR}/${DEP}" "${OUTDIR}"
                then
                    return 1
                fi
                if ! findDeps "${DEPDIR}/${DEP}" "${OUTDIR}"
                then
                    return 1
                fi
            fi
        else
            echo "error: ${DEP} not found for ${FILE}" >&2
            return 1
        fi
    done
    then
        return 1
    fi
    return 0
}

findLibDir() {
    for XDIR in "${G_TARGETDIR}/lib" "${G_TARGETDIR}/usr/lib" "${G_TARGETDIR}/usr/wine/wine-tkg/lib" "${G_TARGETDIR}/usr/lib/gstreamer-1.0"
    do
        test -e "${XDIR}/${1}" && echo "${XDIR}" && return
    done
}

cpLib() {
    cp -P "${1}" "${2}" || return 1
    if test -L "${1}"
    then
        LNK=$(readlink -f "${1}")
        cp -P "${LNK}" "${2}" || return 1
    fi
    return 0
}

G_TARGETDIR="${TARGET_DIR}"
TMPOUT="${BINARIES_DIR}/wine"
TARGET_IMAGE="${BINARIES_DIR}/batocera"

if ! rm -rf "${TMPOUT}"
then
    exit 1
fi
if ! mkdir -p "${TMPOUT}/lib32"
then
    exit 1
fi
if ! mkdir -p "${TMPOUT}/lib32/gstreamer-1.0"
then
    exit 1
fi
if ! mkdir -p "${TMPOUT}/lib32/vdpau"
then
    exit 1
fi
if ! mkdir -p "${TMPOUT}/usr/share/gst-plugins-base"
then
    exit 1
fi
if ! mkdir -p "${TMPOUT}/usr/share/gstreamer-1.0"
then
    exit 1
fi

# libs32
echo
echo "libs..."
echo
cp -prv "${G_TARGETDIR}/usr/lib/gstreamer-1.0/"* "${TMPOUT}/lib32/gstreamer-1.0" || exit 1
cp -prv "${G_TARGETDIR}/usr/share/gst-plugins-base/"* "${TMPOUT}/usr/share/gst-plugins-base" || exit 1
cp -prv "${G_TARGETDIR}/usr/share/gstreamer-1.0/"* "${TMPOUT}/usr/share/gstreamer-1.0" || exit 1
cp -dpv "${G_TARGETDIR}/usr/lib/libXrandr.so"* "${TMPOUT}/lib32" || exit 1
cp -dpv "${G_TARGETDIR}/usr/lib/libXft.so"* "${TMPOUT}/lib32" || exit 1
cp -dpv "${G_TARGETDIR}/usr/lib/libXi.so"* "${TMPOUT}/lib32" || exit 1
cp -dpv "${G_TARGETDIR}/usr/lib/libXinerama.so"* "${TMPOUT}/lib32" || exit 1
cp -prv "${G_TARGETDIR}/usr/lib/vdpau/"* "${TMPOUT}/lib32/vdpau" || exit 1

# libglvnd
echo
echo "libglvnd..."
echo
cp -dpv "${G_TARGETDIR}/usr/lib/libEGL.so"* "${TMPOUT}/lib32" || exit 1
cp -dpv "${G_TARGETDIR}/usr/lib/libGL.so"* "${TMPOUT}/lib32" || exit 1
cp -dpv "${G_TARGETDIR}/usr/lib/libGLdispatch.so"* "${TMPOUT}/lib32" || exit 1
cp -dpv "${G_TARGETDIR}/usr/lib/libGLESv1_CM.so"* "${TMPOUT}/lib32" || exit 1
cp -dpv "${G_TARGETDIR}/usr/lib/libGLESv2.so"* "${TMPOUT}/lib32" || exit 1
cp -dpv "${G_TARGETDIR}/usr/lib/libGLX.so"* "${TMPOUT}/lib32" || exit 1
cp -dpv "${G_TARGETDIR}/usr/lib/libOpenGL.so"* "${TMPOUT}/lib32" || exit 1

# mesa
echo
echo "mesa..."
echo
cp -dpv "${G_TARGETDIR}/usr/lib/libEGL_mesa"* "${TMPOUT}/lib32" || exit 1
cp -dpv "${G_TARGETDIR}/usr/lib/libGLX_mesa"* "${TMPOUT}/lib32" || exit 1

for BIN in \
"${G_TARGETDIR}/usr/wine/wine-tkg/bin/wine" \
"${G_TARGETDIR}/usr/lib/gstreamer-1.0/"*.so \
"${G_TARGETDIR}/usr/lib/libEGL_mesa"* \
"${G_TARGETDIR}/usr/lib/libGLX_mesa"* \
"${G_TARGETDIR}/usr/lib/libGL"* \
"${G_TARGETDIR}/usr/lib/libGLX"* \
"${G_TARGETDIR}/usr/lib/libGLdispatch"* \
"${G_TARGETDIR}/usr/lib/libXrandr"* \
"${G_TARGETDIR}/usr/lib/libXft"* \
"${G_TARGETDIR}/usr/lib/libXi"* \
"${G_TARGETDIR}/usr/lib/libXinerama"* \
"${G_TARGETDIR}/usr/lib/libncurses.so"* \
"${G_TARGETDIR}/usr/lib/libmspack.so"* \
"${G_TARGETDIR}/usr/lib/libdbus"*"so"* \
"${G_TARGETDIR}/usr/lib/libopenal.so"* \
"${G_TARGETDIR}/usr/lib/libvulkan"*"so"* \
"${G_TARGETDIR}/usr/lib/libgcrypt"*"so"* \
"${G_TARGETDIR}/usr/lib/libmpg123"*"so"* \
"${G_TARGETDIR}/usr/lib/libgmp"*"so"* \
"${G_TARGETDIR}/usr/lib/libnettle.so"* \
"${G_TARGETDIR}/usr/lib/libhogweed.so"* \
"${G_TARGETDIR}/usr/lib/libXcomposite.so"* \
"${G_TARGETDIR}/usr/lib/libgnutls"*"so"* \
"${G_TARGETDIR}/usr/lib/libFAudio.so"* \
"${G_TARGETDIR}/usr/lib/libXrender.so"* \
"${G_TARGETDIR}/usr/lib/libXcursor.so"* \
"${G_TARGETDIR}/usr/lib/libxkbregistry.so"* \
"${G_TARGETDIR}/usr/lib/libSDL2"*"so"* \
"${G_TARGETDIR}/usr/lib/libSDL3"*"so"* \
"${G_TARGETDIR}/usr/lib/lib"*"krb5"*"so"* \
"${G_TARGETDIR}/lib/libnss_"*
do
    findDeps "${BIN}" "${TMPOUT}/lib32" || exit 1
done

# dynanically loaded libs
echo
echo "dynanically loaded libs..."
echo
cp -prv "${G_TARGETDIR}/usr/lib/libjpeg.so"* "${TMPOUT}/lib32/" || exit 1
cp -prv "${G_TARGETDIR}/usr/lib/libncurses.so"* "${TMPOUT}/lib32/" || exit 1
cp -prv "${G_TARGETDIR}/usr/lib/libmspack.so"*  "${TMPOUT}/lib32/" || exit 1
cp -prv "${G_TARGETDIR}/usr/lib/libdbus"*"so"*  "${TMPOUT}/lib32/" || exit 1
cp -prv "${G_TARGETDIR}/usr/lib/libopenal.so"*  "${TMPOUT}/lib32/" || exit 1
cp -prv "${G_TARGETDIR}/usr/lib/libvulkan"*"so"*  "${TMPOUT}/lib32/" || exit 1
cp -prv "${G_TARGETDIR}/usr/lib/libgcrypt"*"so"*  "${TMPOUT}/lib32/" || exit 1
cp -prv "${G_TARGETDIR}/usr/lib/libmpg123"*"so"*  "${TMPOUT}/lib32/" || exit 1
cp -prv "${G_TARGETDIR}/usr/lib/libgmp"*"so"*  "${TMPOUT}/lib32/" || exit 1
cp -prv "${G_TARGETDIR}/usr/lib/libnettle.so"*  "${TMPOUT}/lib32/" || exit 1
cp -prv "${G_TARGETDIR}/usr/lib/libhogweed.so"*  "${TMPOUT}/lib32/" || exit 1
cp -prv "${G_TARGETDIR}/usr/lib/libXcomposite.so"*  "${TMPOUT}/lib32/" || exit 1
cp -prv "${G_TARGETDIR}/usr/lib/libgnutls"*"so"*  "${TMPOUT}/lib32/" || exit 1
cp -prv "${G_TARGETDIR}/usr/lib/libFAudio.so"*  "${TMPOUT}/lib32/" || exit 1
cp -prv "${G_TARGETDIR}/usr/lib/libXrender.so"*  "${TMPOUT}/lib32/" || exit 1
cp -prv "${G_TARGETDIR}/usr/lib/libxkbregistry.so"*  "${TMPOUT}/lib32/" || exit 1
cp -prv "${G_TARGETDIR}/usr/lib/libSDL2"*"so"*  "${TMPOUT}/lib32/" || exit 1
cp -prv "${G_TARGETDIR}/usr/lib/libSDL3"*"so"*  "${TMPOUT}/lib32/" || exit 1
cp -prv "${G_TARGETDIR}/usr/lib/lib"*"krb5"*"so"*  "${TMPOUT}/lib32/" || exit 1
cp -prv "${G_TARGETDIR}/lib/libnss_"*"so"*  "${TMPOUT}/lib32/" || exit 1
cp -prv "${G_TARGETDIR}/usr/lib/libpulse"*"so"* "${TMPOUT}/lib32/" || exit 1
cp -prv "${G_TARGETDIR}/usr/lib/libpipewire"*"so"* "${TMPOUT}/lib32/" || exit 1
mkdir -p "${TMPOUT}/lib32/alsa-lib" || exit 1
cp -prv "${G_TARGETDIR}/usr/lib/alsa-lib/libasound_module_"*".so" "${TMPOUT}/lib32/alsa-lib" || exit 1

# pipewire
# if you modify 0.2 and 0.3, these values are hardcoded for SPA_PLUGIN_DIR and PIPEWIRE_MODULE_DIR
echo 
echo "pipewire..."
echo 
cp -prv "${G_TARGETDIR}/usr/lib/spa-0.2"      "${TMPOUT}/lib32/" || exit 1
cp -prv "${G_TARGETDIR}/usr/lib/pipewire-0.3" "${TMPOUT}/lib32/" || exit 1

# installation
echo 
echo "wine installation..."
echo 
mkdir -p "${TMPOUT}/usr/wine/wine-tkg" || exit 1
cp -pr "${G_TARGETDIR}/usr/wine/wine-tkg" "${TMPOUT}/usr/wine/" || exit 1
# remove 32-bit wineserver
rm "${TMPOUT}/usr/wine/wine-tkg/bin/wineserver" || exit 1

# helper bins
echo 
echo " wine helper binaries"
echo 
mkdir -p "${TMPOUT}/usr/bin32" || exit 1
#cp -p "${G_TARGETDIR}/usr/bin/cabextract"          "${TMPOUT}/usr/bin32/" || exit 1
cp -p "${G_TARGETDIR}/usr/bin/gst"* "${TMPOUT}/usr/bin32/" || exit 1

# linuxloader
echo 
echo "linuxloader & additional libraries..."
echo
mkdir -p "${TMPOUT}/usr/bin/linuxloader" || exit 1
mkdir -p "${TMPOUT}/lib32/extralibs" || exit 1
cp -prv "${G_TARGETDIR}/usr/bin/linuxloader/linuxloader"*        "${TMPOUT}/usr/bin/linuxloader/" || exit 1
cp -prv "${G_TARGETDIR}/usr/bin/linuxloader/controls"*    "${TMPOUT}/usr/bin/linuxloader/" || exit 1
cp -prv "${G_TARGETDIR}/usr/bin/linuxloader/crosshairs"   "${TMPOUT}/usr/bin/linuxloader/" || exit 1
cp -prv "${G_TARGETDIR}/usr/bin/linuxloader/extralibs/lib"*"so"* "${TMPOUT}/lib32/extralibs/" || exit 1
cp -prv "${G_TARGETDIR}/usr/lib/libglut.so"*            "${TMPOUT}/lib32/" || exit 1
cp -prv "${G_TARGETDIR}/usr/lib/libGLU.so"*             "${TMPOUT}/lib32/" || exit 1
cp -prv "${G_TARGETDIR}/usr/lib/libX"*"so"*             "${TMPOUT}/lib32/" || exit 1
cp -prv "${G_TARGETDIR}/usr/lib/libSM.so"*              "${TMPOUT}/lib32/" || exit 1
cp -prv "${G_TARGETDIR}/usr/lib/libICE.so"*             "${TMPOUT}/lib32/" || exit 1
cp -prv "${G_TARGETDIR}/usr/lib/libopenal.so"*          "${TMPOUT}/lib32/" || exit 1
cp -prv "${G_TARGETDIR}/usr/lib/libGLEW.so"*            "${TMPOUT}/lib32/" || exit 1
cp -prv "${G_TARGETDIR}/usr/lib/libasound"*"so"*        "${TMPOUT}/lib32/" || exit 1
cp -prv "${G_TARGETDIR}/usr/lib/libmd.so"*              "${TMPOUT}/lib32/" || exit 1
cp -prv "${G_TARGETDIR}/usr/lib/libbsd.so"*             "${TMPOUT}/lib32/" || exit 1
cp -prv "${G_TARGETDIR}/usr/lib/libpcsclite.so"*        "${TMPOUT}/lib32/" || exit 1
mkdir -p "${TMPOUT}/lib32/gbm" || exit 1
cp -prv "${G_TARGETDIR}/usr/lib/gbm/dri_gbm.so"         "${TMPOUT}/lib32/gbm/" || exit 1

# gaelco-loader
echo
echo "gaelco-loader..."
echo
mkdir -p "${TMPOUT}/usr/bin/gaelco-loader" || exit 1
cp -prv "${G_TARGETDIR}/usr/bin/gaelco-loader/gaelco"            "${TMPOUT}/usr/bin/gaelco-loader/" || exit 1
cp -prv "${G_TARGETDIR}/usr/bin/gaelco-loader/gaelco-preload.so" "${TMPOUT}/usr/bin/gaelco-loader/" || exit 1
findDeps "${G_TARGETDIR}/usr/bin/gaelco-loader/gaelco" "${TMPOUT}/lib32" || exit 1
findDeps "${G_TARGETDIR}/usr/bin/gaelco-loader/gaelco-preload.so" "${TMPOUT}/lib32" || exit 1

# pulseaudio
echo 
echo "pulseaudio..."
echo
mkdir -p "${TMPOUT}/lib32/pulseaudio" || exit 1
cp -prv "${G_TARGETDIR}/usr/lib/pulseaudio/"* "${TMPOUT}/lib32/pulseaudio" || exit 1

# wireplumber
echo 
echo "wireplumber..."
echo
mkdir -p "${TMPOUT}/lib32/wireplumber-0.5" || exit 1
cp -prv "${G_TARGETDIR}/usr/lib/wireplumber-0.5/"* "${TMPOUT}/lib32/wireplumber-0.5" || exit 1

# xorg
echo 
echo "xorg..."
echo
mkdir -p "${TMPOUT}/lib32/xorg" || exit 1
cp -prv "${G_TARGETDIR}/usr/lib/xorg/"* "${TMPOUT}/lib32/xorg" || exit 1

# dri
echo 
echo "dri..."
echo 
for i in "${G_TARGETDIR}/usr/lib/dri/"*.so
do
    echo "   "$(basename "${i}")
done
cp -pr "${G_TARGETDIR}/usr/lib/dri" "${TMPOUT}/lib32/dri"
for BIN in "${G_TARGETDIR}/usr/lib/dri/"*.so
do
    findDeps "${BIN}" "${TMPOUT}/lib32" || exit 1
done

# icd.d json files
# path needs to be updated to fit /lib32
echo
echo "icd.d json files..."
echo
mkdir -p "${TMPOUT}/usr/share/vulkan/icd.d" || exit 1
cp -av "${G_TARGETDIR}/usr/share/vulkan/icd.d/intel_hasvk_icd.i686.json" "${TMPOUT}/usr/share/vulkan/icd.d/intel_hasvk_icd.i686.json" || exit 1
cp -av "${G_TARGETDIR}/usr/share/vulkan/icd.d/intel_icd.i686.json" "${TMPOUT}/usr/share/vulkan/icd.d/intel_icd.i686.json" || exit 1
cp -av "${G_TARGETDIR}/usr/share/vulkan/icd.d/radeon_icd.i686.json" "${TMPOUT}/usr/share/vulkan/icd.d/radeon_icd.i686.json" || exit 1
sed -i "s@/usr/lib/@/lib32/@g" "${TMPOUT}/usr/share/vulkan/icd.d/"*i686.json || exit 1

# gamescope wsi layer
echo
echo "gamescope wsi layer..."
echo
mkdir -p "${TMPOUT}/usr/share/vulkan/implicit_layer.d" || exit 1
cp -pv "${G_TARGETDIR}/usr/lib/libVkLayer_FROG_gamescope_wsi_x86.so" "${TMPOUT}/lib32/" || exit 1
findDeps "${G_TARGETDIR}/usr/lib/libVkLayer_FROG_gamescope_wsi_x86.so" "${TMPOUT}/lib32" || exit 1
cp -av "${G_TARGETDIR}/usr/share/vulkan/implicit_layer.d/VkLayer_FROG_gamescope_wsi.x86.json" "${TMPOUT}/usr/share/vulkan/implicit_layer.d/" || exit 1
sed -i "s@/usr/lib/@/lib32/@g" "${TMPOUT}/usr/share/vulkan/implicit_layer.d/VkLayer_FROG_gamescope_wsi.x86.json" || exit 1

# extra helper libraries
# required after bump to glibc 2.34+
echo
echo "extra helper libs..."
echo
cp -pdnv "${G_TARGETDIR}/lib/"* "${TMPOUT}/lib32"

# ld
echo
echo "ld..."
echo
mkdir -p "${TMPOUT}/lib"                                      || exit 1
ENDINGNAME=$(echo "${G_TARGETDIR}/lib32/ld-linux.so."* | sed -e s+'^.*/\([^/]*\)$'+'\1'+)
echo  "   ${ENDINGNAME}"
(cd "${TMPOUT}/lib" && ln -sf "../lib32/${ENDINGNAME}" "${ENDINGNAME}") || exit 1

if echo "${TARGET_IMAGE}" | grep -qE "^/"
then
    XTARGET_IMAGE="${TARGET_IMAGE}"
else
    XTARGET_IMAGE="${PWD}/${TARGET_IMAGE}"
fi

XTARGET_VERSION=$(grep -E "^BATOCERA_SYSTEM_VERSION[ ]*=" "${BR2_EXTERNAL_BATOCERA_PATH}/package/batocera/core/batocera-system/batocera-system.mk" | sed -e s+"^BATOCERA_SYSTEM_VERSION[ ]*=[ ]*\(.*\)[ ]*$"+'\1'+)
XTARGET_ARCH="x86"
XTARGET_FILE="wine-${XTARGET_ARCH}-${XTARGET_VERSION}.tar.lzma"

echo
echo "tar.lzma..."
echo
mkdir -p "${XTARGET_IMAGE}" || exit 1
(cd "${TMPOUT}" && tar cf - * | lzma -c -9 > "${XTARGET_IMAGE}/${XTARGET_FILE}") || exit 1

echo "${XTARGET_IMAGE}/${XTARGET_FILE}"
exit 0
