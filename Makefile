.NOTPARALLEL:
.PHONY: test reproduce pilot benchmark collect score forecast analyze report health verify checkpoint validate status gpu-check
test reproduce pilot benchmark collect score forecast analyze report health verify checkpoint validate status gpu-check:
	$(MAKE) -C research $@
