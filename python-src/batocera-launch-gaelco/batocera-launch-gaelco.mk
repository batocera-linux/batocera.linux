################################################################################
#
# batocera-launch-gaelco
#
################################################################################

BATOCERA_LAUNCH_GAELCO_SETUP_TYPE=hatch
BATOCERA_LAUNCH_GAELCO_DEPENDENCIES = \
	python-batocera-common \
	batocera-launch

$(eval $(local-python-package))
