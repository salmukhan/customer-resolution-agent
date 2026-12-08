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

CREATE TABLE IF NOT EXISTS chunks (
  id serial PRIMARY KEY,
  document_id int NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  strategy text NOT NULL,              -- 'doc' | 'para'
  chunk_index int NOT NULL,
  content text NOT NULL,
  embedding vector(1536) NOT NULL
);