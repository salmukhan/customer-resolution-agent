CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE IF NOT EXISTS documents (
  id serial PRIMARY KEY,
  kind text NOT NULL CHECK (kind IN ('policy', 'catalog', 'article')),
  title text NOT NULL,
  body text NOT NULL,
  source_section text,
  tsv tsvector GENERATED ALWAYS AS (to_tsvector('english', title || ' ' || body)) STORED
);
CREATE INDEX IF NOT EXISTS documents_tsv_idx ON documents USING gin (tsv);