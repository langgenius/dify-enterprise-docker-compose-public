import os
import re

from modifier import TextModifier


resource_path = "docker/nginx"


def search_and_append(file_path, target_line_pattern, new_content, line_offset=0):
    with open(file_path, "r") as f:
        lines = f.readlines()
        for i, line in enumerate(lines):
            if re.match(target_line_pattern, line):
                lines.insert(i + 1 + line_offset, new_content)
                break
    with open(file_path, "w") as f:
        f.writelines(lines)


def docker_entrypoint_shell():
    """
    Patch docker-entrypoint.sh.
    """
    path = os.path.join(resource_path, "docker-entrypoint.sh")

    modifier = TextModifier().open(path)

    modifier.searchNextLineByRegex(
        r"envsubst \'\$\{HTTPS_CONFIG}\' < /etc/nginx/conf\.d/default\.conf\.template > /etc/nginx/conf\.d/default\.conf"
    ).appendLineAfter(
        "envsubst '${{HTTPS_CONFIG}}' < /etc/nginx/conf.d/enterprise.conf.template > /etc/nginx/conf.d/enterprise.conf",
        indent=4,
    )

    modifier.searchNextLineByRegex(
        r"envsubst \"\$env_vars\" < /etc/nginx/conf\.d/default\.conf\.template > /etc/nginx/conf\.d/default\.conf"
    ).appendLineAfter(
        'envsubst "$env_vars" < /etc/nginx/conf.d/enterprise.conf.template > /etc/nginx/conf.d/enterprise.conf'
    ).save()


def defualt_config_template():
    """
    Patch default.conf.template.
    """
    path = os.path.join(resource_path, "conf.d", "default.conf.template")
    new_line = """
    location /console/api/enterprise {
      proxy_pass http://dify-enterprise:8082;
      include proxy.conf;
    }

    location /api/enterprise {
      proxy_pass http://dify-enterprise:8082;
      include proxy.conf;
    }
"""

    modifier = TextModifier().open(path)

    modifier.searchNextLineByRegex(r"^(\s){6}proxy_pass http://web:3000;$").down(
        2
    ).appendBatchLinesAfter(new_line).save()


def enterprise_config_template():
    """
    Add enterprise.conf.template.
    """
    path = os.path.join(resource_path, "conf.d", "enterprise.conf.template")
    new_file_content = """
# Please do not directly edit this file. Instead, modify the .env variables related to NGINX configuration.
server {
    listen ${NGINX_PORT};
    server_name ${ENTERPRISE_SERVER_NAME};

    location /v1 {
      proxy_pass http://dify-enterprise:8082;
      include proxy.conf;
    }

    location /admin-api {
      proxy_pass http://dify-enterprise:8082;
      include proxy.conf;
    }

    location /scim {
      proxy_pass http://dify-enterprise:8082;
      include proxy.conf;
    }

    location / {
      proxy_pass http://dify-enterprise-frontend:3000;
      include proxy.conf;
    }
}
""".lstrip()
    with open(path, "w") as f:
        f.write(new_file_content)


if __name__ == "__main__":
    print("------------------------------------------------------------------------")
    print("Patching NGINX configuration files...")

    docker_entrypoint_shell()
    defualt_config_template()
    enterprise_config_template()

    print("NGINX configuration files patched successfully!")
    print("------------------------------------------------------------------------")
