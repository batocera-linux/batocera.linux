################################################################################
#
# batocera-launch-arcadeduck
#
################################################################################

BATOCERA_LAUNCH_ARCADEDUCK_SETUP_TYPE=hatch
BATOCERA_LAUNCH_ARCADEDUCK_DEPENDENCIES = \
	python-batocera-common \
	batocera-launch

$(eval $(local-python-package))
