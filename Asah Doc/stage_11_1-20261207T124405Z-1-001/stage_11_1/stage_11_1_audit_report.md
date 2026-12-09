
# STAGE 11.1 - EXISTING DATABASE SCHEMA AUDIT

## Project
A26-CS065 - Asah 2026

## Schema Source

FS migration 001_init_schema.sql supplied by user in conversation

The audit is based on the SQL schema definition supplied
in the conversation. It is not a live PostgreSQL inspection.

## Integration Strategy

OPTION A

Preserve the existing Full-Stack database structure and
propose a normalized review_aspects table.

## Existing Tables

| Table | Primary Key |
|---|---|
| users | id |
| authentications | token |
| businesses | id |
| reviews | id |
| ai_cache | id |

## Compatibility Audit

| component               | current_status   | finding                                                | decision                   |
|:------------------------|:-----------------|:-------------------------------------------------------|:---------------------------|
| businesses              | EXISTS           | Business master table is already available.            | REUSE_EXISTING_TABLE       |
| reviews                 | EXISTS           | Main review table is already available.                | PRESERVE_EXISTING_TABLE    |
| external_review_id      | MISSING          | Google Maps reviewId is not stored separately.         | PROPOSE_SCHEMA_EXTENSION   |
| place_id                | MISSING          | Google Maps placeId is not stored.                     | PROPOSE_SCHEMA_EXTENSION   |
| scraped_at              | MISSING          | Scraping timestamp is not stored.                      | PROPOSE_SCHEMA_EXTENSION   |
| review_aspects          | MISSING          | No normalized per-aspect ABSA result table.            | PROPOSE_NEW_TABLE          |
| existing_aspect_columns | EXISTS           | Four wide aspect columns already exist in reviews.     | PRESERVE_FOR_COMPATIBILITY |
| nullable_sentiment      | SUPPORTED        | SQL CHECK constraint permits NULL sentiment.           | PRESERVE_NULL_SEMANTICS    |
| unique_external_review  | MISSING          | No unique constraint for external review identity.     | PROPOSE_UNIQUE_CONSTRAINT  |
| model_metadata          | MISSING          | No dedicated storage for model version and confidence. | STORE_IN_REVIEW_ASPECTS    |

## Integration Decisions

1. Reuse existing businesses table.
2. Preserve existing reviews table.
3. Propose external_review_id, place_id, and scraped_at.
4. Propose a normalized review_aspects table.
5. Preserve existing wide aspect columns for compatibility.
6. Preserve NULL sentiment semantics.
7. Propose place_id + external_review_id as review identity.
8. Store model metadata in review_aspects.

## Data Science Rules

- Sentiment is derived from review text, not star rating.
- ABSA is performed only for Bakso Lintang.
- Competitor data remains descriptive.
- Neutral, mixed, and unreliable results remain unclassified.
- No forced binary sentiment conversion.
- Pseudo-label limitations must be documented.

## Database Safety

- Database modified by notebook: False
- Migration executed by notebook: False
- Database connection performed: False

This stage is a schema audit and integration design only.
No changes are applied to the Full-Stack database.

## Generated At (UTC)

2026-12-06T21:33:56.923538+00:00
