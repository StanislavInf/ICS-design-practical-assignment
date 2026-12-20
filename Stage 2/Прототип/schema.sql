PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS games (
    code TEXT PRIMARY KEY, title TEXT NOT NULL, genre TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS editions (
    code TEXT PRIMARY KEY, game TEXT NOT NULL REFERENCES games(code),
    platform TEXT NOT NULL, title TEXT NOT NULL, published INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS ratings (
    seq INTEGER PRIMARY KEY, event TEXT UNIQUE NOT NULL, player TEXT NOT NULL,
    edition TEXT NOT NULL REFERENCES editions(code), stars INTEGER NOT NULL
        CHECK(typeof(stars) = 'integer' AND stars BETWEEN 1 AND 5),
    review TEXT NOT NULL, at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ratings_history ON ratings(player,edition,at DESC,seq DESC);
CREATE VIEW IF NOT EXISTS current_ratings AS
    SELECT *, game_id AS game FROM (
        SELECT r.*, e.game AS game_id, e.platform,
          row_number() OVER (PARTITION BY player,edition ORDER BY at DESC,seq DESC) rn
        FROM ratings r JOIN editions e ON e.code=r.edition
    ) WHERE rn=1;
CREATE TABLE IF NOT EXISTS sessions (
    code TEXT PRIMARY KEY, player TEXT NOT NULL, entered TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS requests (
    code TEXT PRIMARY KEY, session TEXT NOT NULL REFERENCES sessions(code),
    platforms TEXT NOT NULL, reason TEXT NOT NULL, at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS positions (
    request TEXT NOT NULL REFERENCES requests(code), position INTEGER NOT NULL CHECK(position BETWEEN 1 AND 10),
    game TEXT NOT NULL REFERENCES games(code), PRIMARY KEY(request, game), UNIQUE(request, position)
);
CREATE TABLE IF NOT EXISTS displays (
    code TEXT PRIMARY KEY, request TEXT NOT NULL UNIQUE REFERENCES requests(code), at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS clicks (
    code TEXT PRIMARY KEY, request TEXT NOT NULL, game TEXT NOT NULL, at TEXT NOT NULL,
    FOREIGN KEY(request, game) REFERENCES positions(request, game)
);
CREATE TABLE IF NOT EXISTS drafts (
    source TEXT PRIMARY KEY, revision INTEGER NOT NULL, action TEXT NOT NULL, reason TEXT NOT NULL,
    state TEXT NOT NULL CHECK(state IN ('pending','accepted','rejected')), snapshot TEXT NOT NULL,
    run_id TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS audit (
    seq INTEGER PRIMARY KEY, run_id TEXT NOT NULL, source TEXT NOT NULL,
    revision INTEGER NOT NULL, actor TEXT NOT NULL, step TEXT NOT NULL,
    status TEXT NOT NULL, detail TEXT NOT NULL, ms INTEGER, at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS imported_reviews (
    source TEXT PRIMARY KEY, edition TEXT NOT NULL REFERENCES editions(code), body TEXT NOT NULL
);
