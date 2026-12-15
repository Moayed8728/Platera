# ADR 0003 — Identity boundary and contract approval

Status: public and internal health shipped. ADM-001 backend implements the identity design below; see [administration](../modules/administration.md) for token claims and behaviour. Pending lead review.

The Spring Security foundation permits two GET health routes and denies business routes. Phase 2 will add JWT bearer sessions with verified claims, password hashing, backend authorization and database-derived identities. Flutter route guards use the profile from Java and improve navigation; Java enforces every permission.

Health operations have active OpenAPI specifications. Business operations and internal recommendation payloads are proposed and approved through owner-reviewed contract changes. New packages and Flutter feature directories are created when their first owned task adds files.
