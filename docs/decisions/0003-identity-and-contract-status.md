# ADR 0003 — Identity boundary and contract approval

Status: public and internal health shipped. ADM-001 backend implements the identity design below; see [administration](../modules/administration.md) for token claims and behaviour. Pending lead review.

The Spring Security foundation started with public health and default-denied business routes. ADM-001 adds verified JWT sessions, password hashing and database-derived identity/permissions. Phase 2 recovery opens only the implemented guest browse GETs while preserving existing authentication and admin/merchant rules. Flutter route guards use the Java profile; Java enforces every permission. [Recovery scope and exact contracts](../PHASE_2_RECOVERY.md) require affected-owner review before merge.

Health operations have active OpenAPI specifications. Business operations and internal recommendation payloads are proposed and approved through owner-reviewed contract changes. New packages and Flutter feature directories are created when their first owned task adds files.
