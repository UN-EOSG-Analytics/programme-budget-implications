#!/usr/bin/env python3
"""
Generate vector embeddings for PBIs using Azure OpenAI.

Usage:
    uv run python python/util/generate_embeddings.py
"""

import os
import asyncio
import backoff
import numpy as np
import psycopg2
from psycopg2.extras import execute_values
from dotenv import load_dotenv
from openai import AsyncAzureOpenAI, RateLimitError, APITimeoutError
from tqdm.asyncio import tqdm_asyncio
from typing import Literal
import aiolimiter

# Load environment variables
load_dotenv()

# Database config
DATABASE_URL = os.environ.get("DATABASE_URL")
if not DATABASE_URL:
    raise ValueError("DATABASE_URL environment variable is required")

DB_SCHEMA = os.environ.get("DB_SCHEMA")

# Azure OpenAI config
AZURE_OPENAI_ENDPOINT = os.environ.get("AZURE_OPENAI_ENDPOINT")
AZURE_OPENAI_API_KEY = os.environ.get("AZURE_OPENAI_API_KEY")
AZURE_OPENAI_API_VERSION = os.environ.get("AZURE_OPENAI_API_VERSION", "2025-03-01-preview")

if not AZURE_OPENAI_ENDPOINT or not AZURE_OPENAI_API_KEY:
    raise ValueError("AZURE_OPENAI_ENDPOINT and AZURE_OPENAI_API_KEY are required")

# Initialize async client
async_client = AsyncAzureOpenAI(
    azure_endpoint=AZURE_OPENAI_ENDPOINT,
    api_key=AZURE_OPENAI_API_KEY,
    api_version=AZURE_OPENAI_API_VERSION,
)

# Rate limiter: 100 requests per minute to be safe
rate_limiter = aiolimiter.AsyncLimiter(100, 60)

# Embedding config
EMBEDDING_MODEL = "text-embedding-3-large"
EMBEDDING_DIMENSIONS = 1024
BATCH_SIZE = 64  # Process 64 texts per API call


@backoff.on_exception(
    backoff.expo,
    (RateLimitError, APITimeoutError),
    max_tries=5,
    max_time=300,
    jitter=backoff.random_jitter,
)
async def embeddings_async(
    input_text: list[str],
    model: str = EMBEDDING_MODEL,
    encoding_format: Literal["float", "base64"] = "float",
    dimensions: int = EMBEDDING_DIMENSIONS,
):
    """
    Create embeddings using Azure OpenAI with async client.

    Args:
        input_text: List of texts to embed
        model: Embedding model to use
        encoding_format: Format for embeddings
        dimensions: Number of dimensions for the embedding

    Returns:
        tuple: (embeddings_data, usage)
    """
    async with rate_limiter:
        response = await async_client.embeddings.create(
            input=input_text,
            model=model,
            encoding_format=encoding_format,
            dimensions=dimensions,
        )
    return [item.embedding for item in response.data], response.usage


async def get_embeddings(texts: list[str]) -> np.ndarray:
    """Get embeddings for texts, batching for API."""
    batches = [texts[i : i + BATCH_SIZE] for i in range(0, len(texts), BATCH_SIZE)]
    tasks = [
        embeddings_async(
            input_text=batch,
            model=EMBEDDING_MODEL,
            encoding_format="float",
            dimensions=EMBEDDING_DIMENSIONS,
        )
        for batch in batches
    ]
    results = await tqdm_asyncio.gather(*tasks, desc="Getting embeddings")
    all_embeddings = []
    for embeddings_data, usage in results:
        all_embeddings.extend(embeddings_data)
    return np.array(all_embeddings)


def prepare_text_for_embedding(row: dict) -> str:
    """Prepare text for embedding from a PBI row."""
    parts = []
    if row.get("proper_title"):
        parts.append(f"Title: {row['proper_title']}")
    if row.get("symbol"):
        parts.append(f"Symbol: {row['symbol']}")
    if row.get("subject_terms"):
        parts.append(f"Subjects: {', '.join(row['subject_terms'])}")
    if row.get("text"):
        parts.append(f"Content: {row['text'][:6000]}")
    return "\n".join(parts)


def fetch_pbis_without_embeddings(conn, limit: int = None) -> list[dict]:
    """Fetch PBIs that don't have embeddings yet."""
    print("Fetching PBIs without embeddings...")
    cur = conn.cursor()
    query = f"""
        SELECT id, symbol, proper_title, subject_terms, text
        FROM {DB_SCHEMA}.pbis
        WHERE embedding IS NULL AND (proper_title IS NOT NULL OR text IS NOT NULL)
        ORDER BY id
    """
    if limit:
        query += f" LIMIT {limit}"
    cur.execute(query)
    columns = [desc[0] for desc in cur.description]
    rows = [dict(zip(columns, row)) for row in cur.fetchall()]
    cur.close()
    print(f"  Found {len(rows)} PBIs without embeddings")
    return rows


def update_embeddings(conn, updates: list[tuple[int, list[float]]]):
    """Update embeddings in the database."""
    print(f"Updating {len(updates)} embeddings in database...")
    cur = conn.cursor()
    batch_size = 100
    for i in range(0, len(updates), batch_size):
        batch = updates[i:i + batch_size]
        execute_values(
            cur,
            f"""
            UPDATE {DB_SCHEMA}.pbis AS p
            SET embedding = v.embedding::vector, updated_at = NOW()
            FROM (VALUES %s) AS v(id, embedding)
            WHERE p.id = v.id
            """,
            [(id, f"[{','.join(map(str, emb))}]") for id, emb in batch],
            template="(%s, %s)"
        )
    conn.commit()
    cur.close()
    print("  Done updating embeddings")


async def main(limit: int = None, batch_process_size: int = 500):
    """Main entry point."""
    print("=" * 60)
    print("Generating embeddings for PBIs")
    print("=" * 60)
    print(f"Model: {EMBEDDING_MODEL}, Dimensions: {EMBEDDING_DIMENSIONS}, Batch: {BATCH_SIZE}")
    
    conn = psycopg2.connect(DATABASE_URL)
    try:
        while True:
            pbis = fetch_pbis_without_embeddings(conn, limit=batch_process_size)
            if not pbis:
                print("\nNo more PBIs to process!")
                break
            
            texts = [prepare_text_for_embedding(r) for r in pbis]
            ids = [r["id"] for r in pbis]
            valid_data = [(id, text) for id, text in zip(ids, texts) if text.strip()]
            if not valid_data:
                print("No valid texts to embed")
                break
            
            valid_ids, valid_texts = zip(*valid_data)
            print(f"  {len(valid_texts)} texts ready for embedding")
            
            embeddings = await get_embeddings(list(valid_texts))
            updates = list(zip(valid_ids, embeddings.tolist()))
            update_embeddings(conn, updates)
            
            if limit:
                break
            print(f"\nProcessed {len(updates)} PBIs, checking for more...")
        
        cur = conn.cursor()
        cur.execute(f"SELECT COUNT(*), COUNT(embedding) FROM {DB_SCHEMA}.pbis")
        total, with_emb = cur.fetchone()
        cur.close()
        print(f"\nFinal: {with_emb}/{total} PBIs with embeddings ({100*with_emb/total:.1f}%)")
    finally:
        conn.close()


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Generate embeddings for PBIs")
    parser.add_argument("--limit", type=int, help="Limit number of PBIs to process")
    parser.add_argument("--batch-size", type=int, default=500, help="PBIs per database batch")
    args = parser.parse_args()
    asyncio.run(main(limit=args.limit, batch_process_size=args.batch_size))
