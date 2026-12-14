################################################################################
#
# batocera-launch-xbased
#
################################################################################

BATOCERA_LAUNCH_XBASED_SETUP_TYPE=hatch
BATOCERA_LAUNCH_XBASED_DEPENDENCIES = \
	python-batocera-common \
	batocera-launch

$(eval $(local-python-package))
