import json


class ResponseCache:
    """SQLite cache shared by RAG workers on the same board."""

    def __init__(self, board):
        self.board = board
        with board.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS rag_revision (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    revision INTEGER NOT NULL
                );
                INSERT OR IGNORE INTO rag_revision VALUES (1, 0);
                CREATE TABLE IF NOT EXISTS rag_responses (
                    digest TEXT PRIMARY KEY,
                    response TEXT NOT NULL
                );
            """)
            for table in ("posts", "comments"):
                for event in ("INSERT", "UPDATE", "DELETE"):
                    db.execute(f"""
                        CREATE TRIGGER IF NOT EXISTS invalidate_rag_{table}_{event}
                        AFTER {event} ON {table}
                        BEGIN
                            UPDATE rag_revision SET revision = revision + 1 WHERE id = 1;
                            DELETE FROM rag_responses;
                        END
                    """)

    def lookup(self, digest):
        with self.board.connect() as db:
            revision, response = db.execute("""
                SELECT revision, (SELECT response FROM rag_responses WHERE digest = ?)
                FROM rag_revision WHERE id = 1
            """, (digest,)).fetchone()
        return revision, json.loads(response) if response is not None else None

    def store(self, digest, revision, response):
        with self.board.connect() as db:
            # A write during retrieval or generation makes this answer obsolete.
            db.execute("""
                INSERT OR IGNORE INTO rag_responses (digest, response)
                SELECT ?, ? FROM rag_revision WHERE id = 1 AND revision = ?
            """, (digest, json.dumps(response, ensure_ascii=False), revision))
            db.execute("""
                DELETE FROM rag_responses WHERE rowid IN (
                    SELECT rowid FROM rag_responses ORDER BY rowid DESC LIMIT -1 OFFSET 500
                )
            """)
