include .versions

pull:
	@test -n "$(REF)" || (echo "Usage: make pull REF=<branch|tag|commit>"; exit 1)
	src/pull_community.sh $(REF)

build:
	VERSION=$(VERSION) \
	src/build_enterprise.sh

.PHONY: test-knowledge-fs
test-knowledge-fs:
	python3 .github/scripts/test_knowledge_fs.py

clear:
	sudo rm -rf docker/volumes/app* \
	sudo rm -rf docker/volumes/certbot* \
	sudo rm -rf docker/volumes/db* \
	sudo rm -rf docker/volumes/redis* \
	sudo rm -rf docker/volumes/weaviate* \
	sudo rm -rf docker/volumes/unstructured* \
	sudo rm -rf docker/nginx/conf.d/default.conf \
	sudo rm -rf docker/nginx/conf.d/enterprise.conf
