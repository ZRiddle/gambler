SHELL := /bin/bash
export PAYTHONPATH = .
WORKDIR := .

export LANG=en_US.UTF-8
export LC_ALL=en_US.UTF-8
export LC_CTYPE=en_US.UTF-8

.PHONY: setup
setup:
	@echo "Creating venv..."
	python -m venv venv
	echo "alias gm='python $(WORKDIR)/cli.py'" >> venv/bin/activate
	@source venv/bin/activate
	@echo "Installing requirements..."
	@pip install --upgrade pip
	@pip install -r requirements.txt
