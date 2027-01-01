ALTER TABLE documents
    ADD COLUMN IF NOT EXISTS content_hash TEXT;

ALTER TABLE documents
    ALTER COLUMN content_hash SET NOT NULL;

CREATE UNIQUE INDEX IF NOT EXISTS uq_documents_content_hash
    ON documents(content_hash);
