#!/bin/bash

if [ $# -eq 0 ]; then
  echo "Usage: $0 <commit-hash|tag|branch>"
  exit 1
fi
REPO_REF=$1

# Check if script pull_community.sh is in current directory
if [ -f "src/pull_community.sh" ]; then
    echo "Start pulling..."
else
    echo "Error: please run this script from the root directory of the project"
    exit 1
fi

COMMUNITY_REPO="https://github.com/langgenius/dify.git"
# ==============================Pre-installation Check=======================
# Check if Git is installed
if ! command -v git >/dev/null 2>&1; then
  echo "Error: git is not installed." >&2
  exit 1
fi

WORKDIR=$(pwd)

# ==============================Install Community Version===========================

# Clean community directory
rm -rf src/community/* src/community/.[^.]* 2>/dev/null

# Try shallow clone first (for branches/tags)
if git clone --depth 1 --branch "$REPO_REF" "$COMMUNITY_REPO" src/community/dify 2>/dev/null; then
    echo "Shallow clone successful for ref: $REPO_REF"
else
    echo "Shallow clone failed, attempting full clone..."
    # Full clone and checkout
    git clone "$COMMUNITY_REPO" src/community/dify
    cd src/community/dify || exit 1
    if ! git checkout "$REPO_REF" 2>/dev/null; then
        echo "Error: invalid reference - $REPO_REF not found"
        cd - >/dev/null || exit 1
        rm -rf src/community/dify
        exit 1
    fi
    cd - >/dev/null || exit 1
fi

# Copy contents including hidden files
cp -r src/community/dify/docker/. src/community/

# Cleanup
rm -rf src/community/dify

# ==============================Done===========================
echo "Pull completed for ref: $REPO_REF"
