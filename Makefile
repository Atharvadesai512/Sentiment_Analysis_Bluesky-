.PHONY: test reproduce pilot benchmark collect score forecast analyze report health verify
test reproduce pilot benchmark collect score forecast analyze report health verify:
	$(MAKE) -C research $@
