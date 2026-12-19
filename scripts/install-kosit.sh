#!/bin/sh
# Install the pinned upstream validator in a fresh directory, outside the invoice inbox.
set -eu
dest=${1:-.kosit}
mkdir "$dest"
cd "$dest"
base=https://github.com/itplr-kosit
curl -fLsS --retry 2 --max-time 120 "$base/validator/releases/download/v1.6.3/validator-1.6.3-standalone.jar" -o validator.jar
curl -fLsS --retry 2 --max-time 120 "$base/validator-configuration-xrechnung/releases/download/v2026-08-31/xrechnung-3.0.2-validator-configuration-2026-08-31.zip" -o config.zip
echo '799e64befca97d4080e03608c80b85dd5a5ecc5f4ae4f35d1116ec2855b9a7c9  validator.jar' | sha256sum -c -
echo '2530cd107c414511c5d0462ec10f886910395abfca820db82e83d70bf01221a8  config.zip' | sha256sum -c -
python3 -m zipfile -e config.zip .
test -s scenarios.xml
