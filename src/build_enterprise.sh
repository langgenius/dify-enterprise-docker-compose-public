#!/bin/bash

OUTPUT_DIR="docker"
WORKDIR=$(pwd)
CONFIG_FILE="src/.buildignore"

# check if script build_enterprise.sh is in current directory
if [ -f "src/build_enterprise.sh" ]; then
    echo "- Start building."
else
    echo "Error: please run this script from the root directory of the project"
    exit 1
fi

# clear output directory
if [ -d "$OUTPUT_DIR" ]; then
    echo "- Remove 'docker' directory."
    sudo rm -rf "$OUTPUT_DIR"
fi
mkdir -p $OUTPUT_DIR

# ======================= Build Exclude List ===========================
declare -a EXCLUDE_LIST=()

if [ -f "$CONFIG_FILE" ]; then
    echo "- Reading exclude list from $CONFIG_FILE..."
    while IFS= read -r line || [ -n "$line" ]; do
        # Skip empty lines and comments
        [[ -z "$line" || "$line" =~ ^[[:space:]]*# ]] && continue
        # Trim whitespace
        line=$(echo "$line" | xargs)
        [ -n "$line" ] && EXCLUDE_LIST+=("$line")
    done < "$CONFIG_FILE"

    if [ ${#EXCLUDE_LIST[@]} -gt 0 ]; then
        echo "  Excluding: ${EXCLUDE_LIST[*]}"
    else
        echo "  No exclusions configured."
    fi
else
    echo "- No config file found, copying all community files."
fi

# Function to check if item is in exclude list
is_excluded() {
    local item="$1"
    for excluded in "${EXCLUDE_LIST[@]}"; do
        if [ "$item" == "$excluded" ]; then
            return 0
        fi
    done
    return 1
}

# ======================= Community Installation ===========================
echo "- Community Installation."

for item in src/community/*; do
    basename=$(basename "$item")

    if is_excluded "$basename"; then
        echo "  Skipping (excluded): $basename"
        continue
    fi

    echo "  Copying: $basename"
    cp -r "$item" "$OUTPUT_DIR/"
done

# Copy hidden files (.env.example)
if [ -f "src/community/.env.example" ]; then
    if ! is_excluded ".env.example"; then
        echo "  Copying: .env.example"
        cp "src/community/.env.example" "$OUTPUT_DIR/.env.example"
    fi
fi

cd $WORKDIR

# ======================= Enterprise Installation ===========================
echo "- Enterprise installation."

echo "  Execute python script to generate docker-compose.yaml for enterprise."
python3 src/enterprise/docker-compose-for-enterprise.py || exit $?

echo "  Render optional KnowledgeFS Compose overlay."
sed "s/@VERSION@/${VERSION:?}/g" src/enterprise/docker-compose.knowledge-fs.yaml > "$OUTPUT_DIR/docker-compose.knowledge-fs.yaml"

echo "  Execute python script to generate .env for enterprise."
python3 src/enterprise/env-for-enterprise.py || exit $?

echo "  Add dify-postgresql-init.sql"
cat "src/enterprise/db/dify-postgresql-init.sql" > $OUTPUT_DIR/dify-postgresql-init.sql

echo "  Add dify-mysql-init.sql"
cat "src/enterprise/db/dify-mysql-init.sql" > $OUTPUT_DIR/dify-mysql-init.sql

echo "  Add gateway related configs."
rm -rf $OUTPUT_DIR/gateway_configs
cp -r src/enterprise/gateway_configs $OUTPUT_DIR
rm -rf $OUTPUT_DIR/nginx

echo "  Add enterprise env files."
mkdir -p $OUTPUT_DIR/envs/enterprise
cp -r src/enterprise/envs/. $OUTPUT_DIR/envs/enterprise/

echo "  Add documentation."
cp -r doc $OUTPUT_DIR

# ==============================Done===========================
echo "- Build completed."
