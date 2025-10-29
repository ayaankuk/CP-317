.PHONY: venv install run clean

venv:
	python3 -m venv .venv

install: venv
	. .venv/bin/activate && python3 -m pip install -r requirements.txt

run:
	. .venv/bin/activate && python app.py

clean:
	rm -f afrs.db
	rm -rf __pycache__
