.PHONY: test reproduce pilot benchmark collect score forecast analyze report health verify checkpoint validate
test reproduce pilot benchmark collect score forecast analyze report health verify checkpoint validate:
	$(MAKE) -C research $@
