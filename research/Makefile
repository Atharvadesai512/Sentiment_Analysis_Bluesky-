PYTHON ?= python
.PHONY: test reproduce pilot benchmark collect score forecast analyze report health verify checkpoint validate status gpu-check
test:
	cd .. && $(PYTHON) -m unittest discover -s research/tests -v
reproduce:
	cd .. && $(PYTHON) -m research.reproduce
pilot benchmark collect score forecast analyze report health verify checkpoint validate status gpu-check:
	cd .. && $(PYTHON) -m research.run $@
