PYTHON ?= python
.PHONY: test reproduce pilot benchmark collect score forecast analyze report health verify
test:
	cd .. && $(PYTHON) -m unittest discover -s research/tests -v
reproduce:
	cd .. && $(PYTHON) -m research.reproduce
pilot benchmark collect score forecast analyze report health verify:
	cd .. && $(PYTHON) -m research.run $@
