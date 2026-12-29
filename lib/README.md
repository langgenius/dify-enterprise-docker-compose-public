# License Dev

This is a library for the development of the project.
It's only for local development and should not be used in production.

# Version Information

License verification uses a single architecture-independent WebAssembly module: `libdify_verify.wasm`.

The file is supplied separately by LangGenius and is no longer versioned per release.

# Yaml for local development

```yaml
  dify-enterprise:
      volumes:
        - /<the path of your local machine>/libdify_verify.wasm:/usr/lib/libdify_verify.wasm
      environment:
        DIFY_ENTERPRISE_FAKE_NID: "123"
        ENTERPRISE_VERIFY_LIB: "/usr/lib/libdify_verify.wasm"
        ENTERPRISE_LICENSE_SERVER: ${ENTERPRISE_LICENSE_SERVER:-https://license.dify.dev/server}
```

# Docs

