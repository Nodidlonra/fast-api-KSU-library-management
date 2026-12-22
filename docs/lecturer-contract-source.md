# Lecturer contract source

The lecturer's canonical contract was read from the team repository:

- Repository: <https://github.com/Nodidlonra/library-management-system>
- File: `library-openapi-spec.yaml`
- Canonical file SHA: `174957034965176a652048e1b715439410b0c168`
- Contract: OpenAPI 3.0.3, 32 paths, 44 operations
- Server base URL: `http://localhost:3000/v1`

The implementation registers the same 32 path patterns and 44 operation IDs. The generated FastAPI schema is stored separately as `implementation-openapi.yaml` because framework-generated schemas are not a replacement for the lecturer's original contract. The original team repository was not modified as part of building this new backend.
