################################################################################
#
# batocera-launch-openraven
#
################################################################################

BATOCERA_LAUNCH_OPENRAVEN_SETUP_TYPE=hatch
BATOCERA_LAUNCH_OPENRAVEN_DEPENDENCIES = \
	python-batocera-common \
	batocera-launch

$(eval $(local-python-package))
