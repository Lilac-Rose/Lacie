import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "data" / "mmo.db"


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_db()
    conn.executescript("""
        -- ── Players ──────────────────────────────────────────────────────────
        CREATE TABLE IF NOT EXISTS players (
            user_id     TEXT PRIMARY KEY,
            name        TEXT NOT NULL,
            faction_id  TEXT,                        -- NULL until they join a faction
            origin_id   TEXT,                        -- chosen during character creation
            appearance  TEXT,                        -- optional appearance description
            backstory   TEXT,                        -- optional backstory
            created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            last_active TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        -- One row per skill per player. Level derived from XP in Python.
        CREATE TABLE IF NOT EXISTS player_skills (
            user_id  TEXT NOT NULL REFERENCES players(user_id) ON DELETE CASCADE,
            skill    TEXT NOT NULL,
            xp       INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (user_id, skill)
        );

        -- Carried inventory. Slot limit enforced in Python.
        CREATE TABLE IF NOT EXISTS inventory (
            user_id  TEXT NOT NULL REFERENCES players(user_id) ON DELETE CASCADE,
            item_id  TEXT NOT NULL,
            quantity INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (user_id, item_id)
        );

        -- Bank storage.
        CREATE TABLE IF NOT EXISTS bank (
            user_id  TEXT NOT NULL REFERENCES players(user_id) ON DELETE CASCADE,
            item_id  TEXT NOT NULL,
            quantity INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (user_id, item_id)
        );

        -- Equipped items. Slots defined as constants in items.py.
        CREATE TABLE IF NOT EXISTS equipment (
            user_id TEXT NOT NULL REFERENCES players(user_id) ON DELETE CASCADE,
            slot    TEXT NOT NULL,
            item_id TEXT NOT NULL,
            PRIMARY KEY (user_id, slot)
        );

        -- One active task at a time per player.
        CREATE TABLE IF NOT EXISTS activity (
            user_id    TEXT PRIMARY KEY REFERENCES players(user_id) ON DELETE CASCADE,
            skill      TEXT NOT NULL,
            action     TEXT NOT NULL,
            started_at TIMESTAMP NOT NULL,
            ends_at    TIMESTAMP NOT NULL,
            collected  INTEGER NOT NULL DEFAULT 0
        );

        -- ── Town ─────────────────────────────────────────────────────────────
        -- Single-row table representing the shared settlement.
        CREATE TABLE IF NOT EXISTS town (
            id          INTEGER PRIMARY KEY CHECK (id = 1),  -- enforces single row
            name        TEXT NOT NULL DEFAULT 'The Settlement',
            level       INTEGER NOT NULL DEFAULT 1,
            condition   REAL NOT NULL DEFAULT 100.0,         -- 0.0–100.0
            xp          INTEGER NOT NULL DEFAULT 0,
            last_tick   TIMESTAMP DEFAULT CURRENT_TIMESTAMP  -- last time condition was updated
        );

        -- Buildings that belong to the town.
        -- Faction control determines which faction gets bonuses from each building.
        CREATE TABLE IF NOT EXISTS town_buildings (
            id              TEXT PRIMARY KEY,       -- e.g. 'forge', 'barracks', 'market'
            name            TEXT NOT NULL,
            level           INTEGER NOT NULL DEFAULT 0,
            unlocked        INTEGER NOT NULL DEFAULT 0,  -- 0 = locked, 1 = unlocked
            controlling_faction TEXT,                    -- faction_id or NULL if neutral
            condition       REAL NOT NULL DEFAULT 100.0
        );

        -- ── Town events ──────────────────────────────────────────────────────
        -- Timed events posted to Discord for everyone to participate in.
        CREATE TABLE IF NOT EXISTS town_events (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            type        TEXT NOT NULL,              -- e.g. 'raid', 'harvest', 'expedition'
            description TEXT NOT NULL,
            started_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            ends_at     TIMESTAMP NOT NULL,
            resolved    INTEGER NOT NULL DEFAULT 0,
            reward_data TEXT                        -- JSON blob of rewards when resolved
        );

        CREATE TABLE IF NOT EXISTS town_event_participants (
            event_id    INTEGER NOT NULL REFERENCES town_events(id) ON DELETE CASCADE,
            user_id     TEXT NOT NULL REFERENCES players(user_id) ON DELETE CASCADE,
            contribution INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (event_id, user_id)
        );

        -- ── Faction contributions ─────────────────────────────────────────────
        -- Tracks resources donated to the town, attributed per faction.
        CREATE TABLE IF NOT EXISTS faction_contributions (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id     TEXT NOT NULL REFERENCES players(user_id) ON DELETE CASCADE,
            faction_id  TEXT NOT NULL,
            item_id     TEXT NOT NULL,
            quantity    INTEGER NOT NULL,
            donated_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        -- ── Config ───────────────────────────────────────────────────────────
        -- Key-value store for channel IDs and runtime settings.
        CREATE TABLE IF NOT EXISTS mmo_config (
            key   TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );

        -- ── Flavor text ──────────────────────────────────────────────────────
        -- Staff-added narrative lines. Supplements hardcoded flavor.py pool.
        CREATE TABLE IF NOT EXISTS activity_flavor (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            activity_id TEXT NOT NULL,
            text        TEXT NOT NULL,
            added_by    TEXT,                           -- user_id of contributor
            added_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        -- ── Market ───────────────────────────────────────────────────────────
        -- Player-to-player trading.
        CREATE TABLE IF NOT EXISTS market_listings (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            seller_id   TEXT NOT NULL REFERENCES players(user_id) ON DELETE CASCADE,
            item_id     TEXT NOT NULL,
            quantity    INTEGER NOT NULL,
            price_each  INTEGER NOT NULL,           -- in gold per item
            listed_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            active      INTEGER NOT NULL DEFAULT 1
        );

        -- ── Contracts ─────────────────────────────────────────────────────────
        -- Daily contract board: 3 tasks per player, refreshed every 24h.
        CREATE TABLE IF NOT EXISTS contracts (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id     TEXT NOT NULL REFERENCES players(user_id) ON DELETE CASCADE,
            skill       TEXT NOT NULL,
            item_id     TEXT NOT NULL,
            target_qty  INTEGER NOT NULL,
            progress    INTEGER NOT NULL DEFAULT 0,
            reward_xp   INTEGER NOT NULL,
            reward_gold INTEGER NOT NULL,
            issued_at   TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            completed   INTEGER NOT NULL DEFAULT 0
        );

        -- ── Loadouts ──────────────────────────────────────────────────────────
        -- Named equipment presets players can swap between.
        CREATE TABLE IF NOT EXISTS loadouts (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id    TEXT NOT NULL REFERENCES players(user_id) ON DELETE CASCADE,
            name       TEXT NOT NULL,
            gear_json  TEXT NOT NULL,
            saved_at   TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(user_id, name)
        );

        -- ── Quests ────────────────────────────────────────────────────────────
        -- Tracks how many times each player has collected from each activity.
        -- Incremented on every /mmo collect and /mmo train (inline collect).
        -- Used by quest activity-count requirements.
        CREATE TABLE IF NOT EXISTS activity_counts (
            user_id  TEXT NOT NULL REFERENCES players(user_id) ON DELETE CASCADE,
            activity TEXT NOT NULL,
            count    INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (user_id, activity)
        );

        -- Active quest progress. stage = index into quest.stages the player is on.
        CREATE TABLE IF NOT EXISTS quest_progress (
            user_id    TEXT NOT NULL REFERENCES players(user_id) ON DELETE CASCADE,
            quest_id   TEXT NOT NULL,
            stage      INTEGER NOT NULL DEFAULT 0,
            started_at REAL NOT NULL,
            PRIMARY KEY (user_id, quest_id)
        );

        -- Completed quests.
        CREATE TABLE IF NOT EXISTS quest_completions (
            user_id      TEXT NOT NULL REFERENCES players(user_id) ON DELETE CASCADE,
            quest_id     TEXT NOT NULL,
            completed_at REAL NOT NULL,
            PRIMARY KEY (user_id, quest_id)
        );

        -- ── Achievement diaries ───────────────────────────────────────────────
        CREATE TABLE IF NOT EXISTS achievement_completions (
            user_id      TEXT NOT NULL REFERENCES players(user_id) ON DELETE CASCADE,
            diary_id     TEXT NOT NULL,
            tier         TEXT NOT NULL,  -- 'Easy' | 'Medium' | 'Hard' | 'Elite'
            completed_at REAL NOT NULL,
            PRIMARY KEY (user_id, diary_id, tier)
        );

        -- ── Seed data ────────────────────────────────────────────────────────
        INSERT OR IGNORE INTO town (id) VALUES (1);

        INSERT OR IGNORE INTO town_buildings (id, name, controlling_faction) VALUES
            ('barracks',     'Barracks',     'thornwall'),
            ('arena',        'Arena',        'thornwall'),
            ('forge',        'Forge',        'ashveil'),
            ('library',      'Library',      'ashveil'),
            ('market',       'Market',       'dustroad'),
            ('trading_post', 'Trading Post', 'dustroad');
    """)

    # Migrations for existing DBs
    for col, typedef in [
        ("faction_id",  "TEXT"),
        ("origin_id",   "TEXT"),
        ("appearance",  "TEXT"),
        ("backstory",   "TEXT"),
    ]:
        try:
            conn.execute(f"ALTER TABLE players ADD COLUMN {col} {typedef}")
        except Exception:
            pass

    try:
        conn.execute("ALTER TABLE market_listings ADD COLUMN order_type TEXT NOT NULL DEFAULT 'sell'")
    except Exception:
        pass

    try:
        conn.execute("ALTER TABLE players ADD COLUMN faction_switch_free INTEGER NOT NULL DEFAULT 1")
    except Exception:
        pass

    try:
        conn.execute("ALTER TABLE town_buildings ADD COLUMN progress INTEGER NOT NULL DEFAULT 0")
    except Exception:
        pass

    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS building_donations (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                building_id TEXT NOT NULL REFERENCES town_buildings(id),
                user_id     TEXT NOT NULL REFERENCES players(user_id) ON DELETE CASCADE,
                faction_id  TEXT NOT NULL,
                points      INTEGER NOT NULL,
                donated_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
    except Exception:
        pass

    conn.commit()
    conn.close()
