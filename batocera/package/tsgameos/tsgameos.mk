################################################################################
#
# tsgameos - strato TS GameOS integrato nell'immagine Batocera
#
################################################################################
TSGAMEOS_VERSION = 0.3.0
TSGAMEOS_SITE = $(BR2_EXTERNAL_BATOCERA_PATH)/package/batocera/tsgameos/src
TSGAMEOS_SITE_METHOD = local

define TSGAMEOS_INSTALL_TARGET_CMDS
	mkdir -p $(TARGET_DIR)/usr/lib/tsgame
	cp -r $(@D)/tsgame $(@D)/data $(@D)/bin $(TARGET_DIR)/usr/lib/tsgame/
	chmod +x $(TARGET_DIR)/usr/lib/tsgame/bin/*
	ln -sf /usr/lib/tsgame/bin/tsgame-launch $(TARGET_DIR)/usr/bin/tsgame-launch
	ln -sf /usr/lib/tsgame/bin/tsgame-bios   $(TARGET_DIR)/usr/bin/tsgame-bios
	ln -sf /usr/lib/tsgame/bin/tsgame-hw     $(TARGET_DIR)/usr/bin/tsgame-hw
	ln -sf /usr/lib/tsgame/bin/tsgame-assets $(TARGET_DIR)/usr/bin/tsgame-assets
	mkdir -p $(TARGET_DIR)/usr/share/emulationstation/themes/ts-gameos
	cp -r $(@D)/theme/ts-gameos/theme.xml $(@D)/theme/ts-gameos/art $(TARGET_DIR)/usr/share/emulationstation/themes/ts-gameos/
endef

$(eval $(generic-package))
