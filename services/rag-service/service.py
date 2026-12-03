"""RAG: policy documents are split into chunks, embedded with sentence-transformers and stored in pgvector.
A question is embedded the same way and the closest chunks are returned with their policy id."""
import glob
import os
import time

import psycopg

import config

PLACEHOLDER = [{"policy_id": "POL-HELLO-001", "text": "Hello policy: every recommendation is approved by a person.", "score": 0.0}]

SCHEMA = """
CREATE SCHEMA IF NOT EXISTS ai;          -- our own schema inside central-db
CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE IF NOT EXISTS policy_chunks (
    id        BIGSERIAL PRIMARY KEY,
    policy_id TEXT NOT NULL,
    source    TEXT NOT NULL,
    chunk     INT  NOT NULL,
    text      TEXT NOT NULL,
    embedding vector(384) NOT NULL,
    UNIQUE (source, chunk)
);
"""


def wait_for_db(tries=30):
    """central-db may still be starting: it is in another compose file, so compose cannot wait for it."""
    for _ in range(tries):
        try:
            psycopg.connect(config.AI_DB_URL, connect_timeout=3).close()
            return
        except psycopg.OperationalError:
            time.sleep(2)
    raise RuntimeError("central-db not reachable")


def load_documents():
    """(file name, text) for every policy document: from S3 if S3_BUCKET is set, else the policies/ folder."""
    if config.S3_BUCKET:
        try:
            docs = list(from_s3())
            print(f"[{config.AGENT}] read {len(docs)} policies from s3://{config.S3_BUCKET}/{config.S3_PREFIX}", flush=True)
            return docs
        except Exception as exc:              # no AWS credentials, no network...
            print(f"[{config.AGENT}] S3 not reachable, using the policies/ folder: {exc}", flush=True)
    return [(os.path.basename(p), open(p).read()) for p in sorted(glob.glob("policies/*.md"))]


def from_s3():
    import boto3
    s3 = boto3.client("s3")
    for obj in s3.list_objects_v2(Bucket=config.S3_BUCKET, Prefix=config.S3_PREFIX).get("Contents", []):
        if obj["Key"].endswith((".md", ".txt")):
            body = s3.get_object(Bucket=config.S3_BUCKET, Key=obj["Key"])["Body"].read().decode()
            yield obj["Key"].rsplit("/", 1)[-1], body


def policy_id(file_name):
    return "-".join(file_name.split("-")[:2])          # "POL-001-transfer-approval.md" -> "POL-001"


class Service:
    HELLO_TOPICS = []

    def __init__(self, bus):
        self.bus = bus
        self.model = None                     # stays None without a database: placeholder answers
        if config.AI_DB_URL:
            try:
                wait_for_db()
                self.ingest()
            except Exception as exc:
                print(f"[{config.AGENT}] could not load the policies, using the placeholder: {exc}", flush=True)

    def ingest(self):
        """Embed every policy document and (re)write its chunks in pgvector. Runs once at start-up."""
        from langchain_text_splitters import RecursiveCharacterTextSplitter
        from sentence_transformers import SentenceTransformer

        model = SentenceTransformer(config.EMBEDDING_MODEL)
        splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=50)
        with psycopg.connect(config.AI_DB_URL, autocommit=True) as db:
            db.execute(SCHEMA)
            for name, text in load_documents():
                chunks = splitter.split_text(text)
                vectors = model.encode(chunks, normalize_embeddings=True)
                with db.transaction():
                    db.execute("DELETE FROM policy_chunks WHERE source = %s", (name,))
                    for i, (chunk, vector) in enumerate(zip(chunks, vectors)):
                        db.execute("INSERT INTO policy_chunks (policy_id, source, chunk, text, embedding) "
                                   "VALUES (%s, %s, %s, %s, %s::vector)",
                                   (policy_id(name), name, i, chunk, str(vector.tolist())))
                print(f"[{config.AGENT}] loaded {name}: {len(chunks)} chunks", flush=True)
        self.model = model

    def retrieve(self, question, top_k=2):
        if self.model is None:
            return PLACEHOLDER
        vector = str(self.model.encode(question, normalize_embeddings=True).tolist())
        with psycopg.connect(config.AI_DB_URL) as db:
            rows = db.execute("SELECT policy_id, text, 1 - (embedding <=> %s::vector) FROM policy_chunks "
                              "ORDER BY embedding <=> %s::vector LIMIT %s", (vector, vector, top_k)).fetchall()
        return [{"policy_id": p, "text": t, "score": round(float(s), 3)} for p, t, s in rows]

    def answer(self, text):
        best = self.retrieve(text)[0]
        return f"[{best['policy_id']}] {best['text'][:200]}"

    def http(self, path, text):
        return 200, {"service": config.AGENT, "received": text, "reply": f"hit {config.AGENT}",
                     "passages": self.retrieve(text)}
