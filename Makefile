SHELL := /bin/bash
export PAYTHONPATH = .
DIR := ${CURDIR}


export LANG=en_US.UTF-8
export LC_ALL=en_US.UTF-8
export LC_CTYPE=en_US.UTF-8

.PHONY: setup
setup:
	@echo "Creating venv..."
	@python -m venv venv
	@echo "alias gm='python cli.py'" >> "$(DIR)/venv/bin/activate"
	@cd $(DIR)/venv/bin  & source activate
	@cd $(DIR)
	@echo "Installing requirements..."
	@pip install --upgrade pip
	@pip install -r $(DIR)/requirements.txt
	@echo "Done..."
