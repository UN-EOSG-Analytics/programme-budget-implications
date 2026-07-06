-- PBI (Programme Budget Implications) table
-- Run: psql $DATABASE_URL -f sql/pbi_table.sql
--
-- AZURE SETUP: pg_vector extension must be enabled on your Azure PostgreSQL Flexible Server
-- In Azure Portal: Go to your PostgreSQL server -> Server parameters -> Search "azure.extensions"
-- Add "vector" to the list of allowed extensions, then save and restart if needed.

CREATE EXTENSION IF NOT EXISTS vector;

--------------------------------------------------------------------------------
-- PBIs TABLE
--------------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS pbis.pbis (
  id SERIAL PRIMARY KEY,
  
  -- Core identifiers
  record_number TEXT,
  symbol TEXT NOT NULL,
  symbol_split TEXT[],
  symbol_split_n INTEGER,
  
  -- Session/year info
  session_or_year TEXT,
  date TEXT,
  date_year INTEGER,
  publication_date TEXT,
  
  -- Title fields
  proper_title TEXT,
  title TEXT,
  subtitle TEXT[],
  other_title TEXT,
  uniform_title TEXT,
  
  -- Classification
  resource_type_level2 TEXT[],
  resource_type_level3 TEXT[],
  
  -- Organizational
  un_body TEXT,
  corporate_name_level1 TEXT,
  corporate_name_level2 TEXT,
  conference_name TEXT,
  
  -- Subject/Agenda
  subject_terms TEXT[],
  agenda_document_symbol TEXT,
  agenda_item_number TEXT[],
  agenda_item_title TEXT[],
  agenda_subjects TEXT[],
  related_resource_identifier TEXT[],
  
  -- Computed/derived
  is_part BOOLEAN DEFAULT FALSE,
  symbol_without_prefix TEXT,
  symbol_without_prefix_split TEXT[],
  symbol_without_prefix_split_n INTEGER,
  
  -- Notes
  note TEXT,
  
  -- Full text content
  text TEXT,
  
  -- Vector embedding for semantic similarity search (1024 dimensions for text-embedding-3-large)
  embedding vector(1024),
  
  -- Complete raw JSON dump of the original record
  raw_json JSONB,
  
  -- Timestamps
  created_at TIMESTAMPTZ DEFAULT NOW(),
  updated_at TIMESTAMPTZ DEFAULT NOW(),
  
  -- Constraints
  CONSTRAINT unique_pbi_symbol UNIQUE (symbol)
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_pbis_symbol ON pbis.pbis (symbol);
CREATE INDEX IF NOT EXISTS idx_pbis_proper_title ON pbis.pbis (proper_title);
CREATE INDEX IF NOT EXISTS idx_pbis_date_year ON pbis.pbis (date_year);
CREATE INDEX IF NOT EXISTS idx_pbis_resource_type_level3 ON pbis.pbis USING GIN (resource_type_level3);
CREATE INDEX IF NOT EXISTS idx_pbis_subject_terms ON pbis.pbis USING GIN (subject_terms);
CREATE INDEX IF NOT EXISTS idx_pbis_raw_json ON pbis.pbis USING GIN (raw_json);

-- Full-text search index
CREATE INDEX IF NOT EXISTS idx_pbis_text_search ON pbis.pbis USING GIN (to_tsvector('english', COALESCE(text, '')));

-- Vector similarity search index (HNSW)
CREATE INDEX IF NOT EXISTS idx_pbis_embedding 
ON pbis.pbis 
USING hnsw (embedding vector_cosine_ops)
WITH (m = 16, ef_construction = 64);

COMMENT ON COLUMN pbis.pbis.embedding IS 'Vector embedding from text-embedding-3-large (1024 dimensions) for semantic similarity search';

-- Grant for the dedicated app role (created in sql/migrations/001_create_app_role.sql).
-- The app only reads PBI data; writes come from the Python pipeline.
-- Guarded so this file also runs on databases where the role doesn't exist yet.
DO $$
BEGIN
  IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'pbis_app') THEN
    GRANT USAGE ON SCHEMA pbis TO pbis_app;
    GRANT SELECT ON pbis.pbis TO pbis_app;
  END IF;
END $$;
