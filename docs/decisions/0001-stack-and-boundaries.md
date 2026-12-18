# ADR 0001 — Monorepo and service boundaries

Status: implemented for the foundation, academic scope pending proposal comparison.

Use Flutter 3.47.9, Java 21 and Spring Boot 4.2.1, Python 3.12 and PostgreSQL 17. Java stays a modular monolith with one transactional database. The cognitive service is a replaceable private Python component so its algorithms can be tested independently of Android and Java. An integrated Java cognitive engine would reduce deployment pieces but diverge from the team's Python direction. Additional business microservices would add replicated ownership and transaction concerns.

Spring Boot 4.2.1 is compatible with Java 21 and Maven 3.9.16. Flyway migration validation is enabled. PostgreSQL data is independent per Compose project. Release profiles and container base-image digests are deployment follow-ups. [Spring Boot installation requirements](https://docs.spring.io/spring-boot/4.2/system-requirements.html)
