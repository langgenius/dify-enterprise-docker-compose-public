#!/bin/bash

echo "Tag: $TAG_NAME"
CURRENT_DIR=$(pwd)

echo "Current directory: $CURRENT_DIR"
echo "Starting packaging..."

# Copy docker content to /tmp/build
mkdir -p /tmp/build
cp -r docker/* /tmp/build
cp -r docker/.[^.]* /tmp/build
cd /tmp/build

# Pack
rm -rf .git .github .gitignore README.md

mkdir -p /tmp/release
tar -czf /tmp/release/dify-docker-compose-$TAG_NAME.tgz -C . $(ls -A)

cd $CURRENT_DIR
