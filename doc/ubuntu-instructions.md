# Installation on a Virtual Machine (for simulation only)

## Introduction
This short document includes some notes took during the installation of pySimCoder.

Reference packages:
- Ubuntu 26.04.1 LTS, running on Virtualbox
- pySimCoder hash: `365d3c90cc9c819bcceb563367af30d7655358ad` ;

The installation steps documented in this guide have been executed and reported working on a clean system on 29/12/2026.

## Ubuntu installation
First of all, a fresh Ubuntu VM has been created.
- Starting point: latest Ubuntu image available on the Ubuntu website;
- Selected an unattended installation, with Virtualbox extensions installed by default.
- After the reboot, reloaded package index and updated all packages using:
  ```
  apt-get update
  apt-get upgrade
  ```
- Reinstalled VirtualBox extensions and rebooted.

## Package Installation
The following packages have been installed:

```
apt-get install \
	git \
	make \
	gcc \
	python3-pip \
	python3-venv \
	python3-qtpy-pyside6 \
	python3-pyqtgraph
```

## Python package installation
After that, the following command has been issued as a user in order to configurev the python environment:
```
pip config set global.break-system-packages true
pip install control
pip install slycot
pip install pyshv
```

In the `.bashrc` file, added the line:
```
export PATH=/home/<username>/.local/bin:$PATH
```
(where `<username>` is your username). Please restart your shell in order for the change to take effect.

## pySimCoder configuration

The following commands have been used to configure pySimCoder:
```
git clone https://github.com/robertobucher/pysimCoder.git
cd pysimCoder
pip	install -r requirements .txt
cd toolbox/supsictrl
pip install .
cd ..
cd supsisim
pip install .
cd ../..
make sim_lib
```

Then, populate `/usr/local/bin` with a set of shortcuts:
```
sudo make link
```
(If you do not want to modify the global directory space, 
you can use also the variant `make link_local` to populate 
`~/.local/bin` that you inserted in the PATH at the previous step)

Finally, populate the `.bashrc` with a number of default values:
```
make user
```
In order to apply the changes, exit from the terminal and restart it.

## pysimCoder startup

In order to start pySimCoder, do:
```
./pysim-run.sh
```
