.PHONY: test reproduce pilot benchmark collect score forecast analyze report health verify checkpoint validate status
test reproduce pilot benchmark collect score forecast analyze report health verify checkpoint validate status:
	$(MAKE) -C research $@
