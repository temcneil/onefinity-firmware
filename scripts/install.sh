#!/bin/bash

UPDATE_AVR=true
UPDATE_PY=true
REBOOT=false

while [ $# -gt 0 ]; do
    case "$1" in
        --no-avr) UPDATE_AVR=false ;;
        --no-py) UPDATE_PY=false ;;
    esac
    shift 1
done


if $UPDATE_PY; then
    systemctl stop bbctrl

    # Update service
    rm -f /etc/init.d/bbctrl
    cp scripts/bbctrl.service /etc/systemd/system/
    systemctl daemon-reload
    systemctl enable bbctrl
fi

# Only reflash the AVR (motor controller) when its firmware actually changed.
# A power cut during a flash is the riskiest moment of an install, and this
# firmware reuses Onefinity's 1.6.6 AVR image unchanged.
AVR_HEX=src/avr/bbctrl-avr-firmware.hex
AVR_HASH_FILE=/var/lib/bbctrl/avr-firmware.sha256
AVR_HASH=$(sha256sum $AVR_HEX | cut -d' ' -f1)
if $UPDATE_AVR && [ -e $AVR_HASH_FILE ] && \
       [ "$(cat $AVR_HASH_FILE)" = "$AVR_HASH" ]; then
    echo "AVR firmware unchanged, not reflashing"
    UPDATE_AVR=false
fi

if $UPDATE_AVR; then
    chmod +x ./scripts/avr109-flash.py
    ./scripts/avr109-flash.py $AVR_HEX &&
        echo $AVR_HASH > $AVR_HASH_FILE
fi

# Update config.txt
./scripts/edit-boot-config max_usb_current=1
./scripts/edit-boot-config config_hdmi_boost=8

# TODO Enable GPU
#./scripts/edit-boot-config dtoverlay=vc4-kms-v3d
#./scripts/edit-boot-config gpu_mem=16
#chmod ug+s /usr/lib/xorg/Xorg

# Use the full screen resolution
# grep "^framebuffer_width=1280$" /boot/config.txt >/dev/null
# if [ $? -eq 0 ]; then
#     mount -o remount,rw /boot &&
#     sed -i 's/^\(framebuffer_.*\)$/#\1/g' /boot/config.txt
#     mount -o remount,ro /boot
#     REBOOT=true
# fi

# Fix camera
grep dwc_otg.fiq_fsm_mask /boot/cmdline.txt >/dev/null
if [ $? -ne 0 ]; then
    mount -o remount,rw /boot &&
    sed -i 's/\(.*\)/\1 dwc_otg.fiq_fsm_mask=0x3/' /boot/cmdline.txt
    mount -o remount,ro /boot
    REBOOT=true
fi

# Enable memory cgroups
grep cgroup_memory /boot/cmdline.txt >/dev/null
if [ $? -ne 0 ]; then
    mount -o remount,rw /boot &&
    sed -i 's/\(.*\)/\1 cgroup_memory=1/' /boot/cmdline.txt
    mount -o remount,ro /boot
    REBOOT=true
fi

# Remove Hawkeye
if [ -e /etc/init.d/hawkeye ]; then
    apt-get remove --purge -y hawkeye
fi

# Decrease boot delay
sed -i 's/^TimeoutStartSec=.*$/TimeoutStartSec=1/' \
    /etc/systemd/system/network-online.target.wants/networking.service

# Change to US keyboard layout
sed -i 's/^XKBLAYOUT="gb"$/XKBLAYOUT="us" # Comment stops change on upgrade/' \
    /etc/default/keyboard

# Setup USB stick automount
diff ./scripts/11-automount.rules /etc/udev/rules.d/11-automount.rules \
     >/dev/null
if [ $? -ne 0 ]; then
  cp ./scripts/11-automount.rules /etc/udev/rules.d/
  sed -i 's/^\(MountFlags=slave\)/#\1/' \
      /lib/systemd/system/systemd-udevd.service
  REBOOT=true
fi

# Increase swap
grep 'CONF_SWAPSIZE=1000' /etc/dphys-swapfile >/dev/null
if [ $? -ne 0 ]; then
    sed -i 's/^CONF_SWAPSIZE=.*$/CONF_SWAPSIZE=1000/' /etc/dphys-swapfile
    REBOOT=true
fi

# Install .Xresources & .xinitrc
cp scripts/Xresources ~pi/.Xresources
chown pi:pi ~pi/.Xresources
# The browser's start options live in .xinitrc, read only when the screen
# starts, so restart when they change
if ! diff -q scripts/xinitrc ~pi/.xinitrc >/dev/null 2>&1; then
    REBOOT=true
fi
cp scripts/xinitrc ~pi/.xinitrc
chmod +x ~pi/.xinitrc
chown pi:pi ~pi/.xinitrc

#Configure the "ratpoison" window manager
if [ ! -e ~pi/.ratpoisonrc ]; then
    cp scripts/ratpoisonrc ~pi/.ratpoisonrc
    chmod 644 ~pi/.ratpoisonrc
    chown pi:pi ~pi/.ratpoisonrc
fi

# Install bbserial
MODSRC=src/bbserial/bbserial.ko
MODDST=/lib/modules/$(uname -r)/kernel/drivers/tty/serial/bbserial.ko
diff -q $MODSRC $MODDST 2>/dev/null >/dev/null
if [ $? -ne 0 ]; then
    cp $MODSRC $MODDST
    depmod
    REBOOT=true
fi

# ffmpeg for the Tapo camera still (bundled, Raspbian Stretch can't install it)
FFMPEG_DIR=/usr/local/lib/onefinity-todd
if [ -f bin/ffmpeg ] && ! cmp -s bin/ffmpeg $FFMPEG_DIR/ffmpeg; then
    mkdir -p $FFMPEG_DIR
    cp bin/ffmpeg $FFMPEG_DIR/ffmpeg.new
    chmod 755 $FFMPEG_DIR/ffmpeg.new
    mv $FFMPEG_DIR/ffmpeg.new $FFMPEG_DIR/ffmpeg
fi

# Remote Diagnostics was removed (3.1.1): stop any tunnel it started and
# delete the downloaded script
pkill -f /tmp/ngrok/1f-ngrok.sh 2>/dev/null
killall ngrok 2>/dev/null
rm -rf /tmp/ngrok

# Clean shutdown screen (3.6.0): Shut down now halts instead of powering off
# (the Pi can't cut its own power, which ended in a kernel panic on screen),
# and at the very end a "Safe to turn off the power" picture is drawn on the
# screen. The Booting... splash is no longer shown while shutting down.
HALT_DIR=/usr/local/lib/onefinity-todd/halt-screen
mkdir -p $HALT_DIR
cp scripts/halt-screen/panel.size scripts/halt-screen/panel-*.z $HALT_DIR/
mkdir -p /lib/systemd/system-shutdown
cp scripts/halt-screen/onefinity-todd-screen /lib/systemd/system-shutdown/
chmod 755 /lib/systemd/system-shutdown/onefinity-todd-screen
systemctl mask plymouth-halt.service plymouth-poweroff.service >/dev/null 2>&1

# Boot splash in the touchscreen's look (4.0.0): Onefinity logo, "Starting
# up...", unofficial-build note. Its own theme, so the stock one stays installed.
SPLASH_DIR=/usr/share/plymouth/themes/onefinity-todd
if [ -d /usr/share/plymouth/themes ]; then
    mkdir -p $SPLASH_DIR
    cp scripts/splash/onefinity-todd.plymouth scripts/splash/onefinity-todd.script \
        scripts/splash/splash.png $SPLASH_DIR/
    if which plymouth-set-default-theme >/dev/null 2>&1; then
        [ "$(plymouth-set-default-theme)" = onefinity-todd ] ||
            plymouth-set-default-theme onefinity-todd
    else
        printf '[Daemon]\nTheme=onefinity-todd\n' > /etc/plymouth/plymouthd.conf
    fi
fi

# Install rc.local
cp scripts/rc.local /etc/

# Ensure that the watchdog python library is installed
pip3 list --format=columns | grep watchdog >/dev/null
if [ $? -ne 0 ]; then
    pip3 install scripts/pathtools-0.1.2.tar.gz scripts/watchdog-v0.10.6.tar.gz
fi

# SMB library for NAS backups. Pure Python, shipped unpacked in lib/pylib and
# copied to its own folder; Backup.py adds that folder to its import path.
# (3.2.0 to 3.9.1 used pip3 on the sdists, which failed on real controllers.)
PYLIB_DIR=/usr/local/lib/onefinity-todd/pylib
if [ -d lib/pylib ]; then
    rm -rf $PYLIB_DIR.new
    mkdir -p /usr/local/lib/onefinity-todd
    cp -r lib/pylib $PYLIB_DIR.new
    chmod -R a+rX $PYLIB_DIR.new
    rm -rf $PYLIB_DIR
    mv $PYLIB_DIR.new $PYLIB_DIR
fi

# Install bbctrl
if $UPDATE_PY; then
    rm -rf /usr/local/lib/python*/dist-packages/bbctrl-*
    ./setup.py install --force
    service bbctrl restart
    HTTP_DIR=$(find /usr/local/lib/ -type d -name "http")
    chmod 777 $HTTP_DIR
fi

# Expand the file system if necessary
chmod +x ./scripts/resize_root_fs.sh
./scripts/resize_root_fs.sh
if [ $? -eq 0 ]; then
    REBOOT=true
fi

# Install our logrotate config
cp ./scripts/bbctrl-logrotate /etc/logrotate.d/bbctrl
chown root:root /etc/logrotate.d/bbctrl

# Ensure logrotate runs on every boot (for systems with no network, thus bad clock)
if [ ! -e /etc/cron.d/reboot ]; then
    cp ./scripts/cron_d_reboot /etc/cron.d/reboot
    mkdir -p /etc/cron.reboot
    cp ./scripts/cron_reboot_logrotate /etc/cron.reboot/logrotate
fi

# Delete some cookies that were left behind in older images
chmod +x ./scripts/delete-cookies.py
./scripts/delete-cookies.py
pkill -HUP chromium # Force Chromium to restart, to see the cookie changes

# Get rid of some old files that were left behind in older images
rm -rf /home/pi/hostinfo.txt
rm -rf /home/pi/ssidinfo.txt
rm -rf /home/Downloads/bbctrl-20200415.json
rm -rf /home/bbmc/bbctrl-1.0.0.tar.bz2
rm -rf /home/bbmc/hostinfo.sh
rm -rf /home/bbmc/index.html
rm -rf /home/bbmc/favicon.ico

# Force a logrotate to get everything into a good state
logrotate -f /etc/logrotate.conf

sync

if $REBOOT; then
    echo "Rebooting"
    reboot
fi

echo "Install complete"
