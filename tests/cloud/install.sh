set -eu
mkdir -p /tmp/build
cd /tmp/build
tar -xf -
pip wheel . -w /tmp/local >/tmp/build.log
python -m venv --clear /tmp/clean
/tmp/clean/bin/pip install --no-index --find-links=/tmp/local shellphone >/tmp/install.log
/tmp/clean/bin/python -c 'from importlib.metadata import version; print("Installed shellphone", version("shellphone"))'
