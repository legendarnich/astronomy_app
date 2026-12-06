CREATE TABLE IF NOT EXISTS users(                               --Таблица пользователей
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    login           TEXT    NOT NULL UNIQUE,
    password_hash   TEXT    NOT NULL,
    created_at      TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS blocks(                              --Таблица блоков
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL UNIQUE,
    order_num   INTEGER NOT NULL UNIQUE CHECK(order_num > 0),
    xp_reward   INTEGER NOT NULL CHECK(xp_reward > 0),
    rarity      TEXT    NOT NULL CHECK(rarity IN ('bronze', 'silver', 'gold'))
);

CREATE TABLE IF NOT EXISTS topics(                              --Таблица тем
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    block_id        INTEGER NOT NULL,
    title           TEXT    NOT NULL UNIQUE,
    text_content    TEXT    NOT NULL,
    card_summary    TEXT    NOT NULL,
    image_path      TEXT    NOT NULL,
    order_num       INTEGER NOT NULL CHECK(order_num > 0),

    FOREIGN KEY (block_id) REFERENCES blocks(id) ON DELETE RESTRICT,
    UNIQUE (block_id, order_num)
);

CREATE TABLE IF NOT EXISTS celestial_objects(                   --Таблица косм. объектов
    id                          INTEGER PRIMARY KEY AUTOINCREMENT,
    topic_id                    INTEGER NOT NULL,
    name                        TEXT    NOT NULL UNIQUE,
    object_type                 TEXT    NOT NULL CHECK(object_type IN ('star', 'planet')),
    color                       TEXT NOT NULL,
    diameter_km                 REAL    NOT NULL CHECK(diameter_km > 0),
    mass_kg                     REAL    NOT NULL CHECK(mass_kg > 0),
    semi_major_axis_au          REAL    NOT NULL,           -- Большая полуось орбиты в а.е.
    orbital_period_days         REAL,                       -- Орбитальный период в днях
    mean_longitude_j2000_deg    REAL,                       -- средняя долгота планеты 1-го января 2000г. в 12:00, в градусах
    features                    TEXT    NOT NULL,
    fact                        TEXT NOT NULL,

    FOREIGN KEY (topic_id) REFERENCES topics(id) ON DELETE RESTRICT,
    CHECK (
         (object_type = 'star' AND semi_major_axis_au = 0)      -- У Солнца полуось = 0. NULL нельзя, т.к. используется в формуле
         OR
         (object_type = 'planet' AND semi_major_axis_au > 0)    -- У планет полуось больше 0
    ),

    CHECK (
         (object_type = 'star' AND orbital_period_days IS NULL)         -- У Солнца нет орбитального периода
         OR
         (object_type = 'planet' AND orbital_period_days IS NOT NULL    -- У планет орбитальный период не NULL и больше нуля
                                 AND orbital_period_days > 0)
    ),

    CHECK (
         (object_type = 'star' AND mean_longitude_j2000_deg IS NULL)                -- У Солнца нет долготы
         OR
         (object_type = 'planet' AND mean_longitude_j2000_deg IS NOT NULL           -- У планет долгота не NULL
                                 AND (mean_longitude_j2000_deg >= 0 AND mean_longitude_j2000_deg < 360))    -- и значения от 0 до 360
    )
);

CREATE TABLE IF NOT EXISTS questions(                           --Таблица вопросов
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    topic_id        INTEGER NOT NULL,
    question_text   TEXT    NOT NULL,
    option_a        TEXT    NOT NULL,
    option_b        TEXT    NOT NULL,
    option_c        TEXT    NOT NULL,
    correct_option  TEXT    NOT NULL CHECK(correct_option IN ('a', 'b', 'c')),

    FOREIGN KEY (topic_id) REFERENCES topics(id) ON DELETE RESTRICT,
    UNIQUE(topic_id,question_text)

);

CREATE TABLE IF NOT EXISTS test_attempts(                       --Таблица попыток прохождения тестов
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL,
    topic_id        INTEGER NOT NULL,
    attempted_at    TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    correct_count   INTEGER NOT NULL CHECK(correct_count >= 0),
    total_count     INTEGER NOT NULL CHECK(total_count > 0),
    is_passed       INTEGER NOT NULL CHECK(is_passed IN (0,1)),

    FOREIGN KEY (user_id)  REFERENCES users(id)  ON DELETE CASCADE,
    FOREIGN KEY (topic_id) REFERENCES topics(id) ON DELETE RESTRICT,
    CHECK(correct_count <= total_count)
);

CREATE TABLE IF NOT EXISTS user_cards(                          --Таблица карт пользователей
    user_id     INTEGER NOT NULL,
    topic_id    INTEGER NOT NULL,
    obtained_at TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (user_id, topic_id),
    FOREIGN KEY (user_id)  REFERENCES users(id)  ON DELETE CASCADE,
    FOREIGN KEY (topic_id) REFERENCES topics(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS achievements(                        --Таблица достижений
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    code        TEXT NOT NULL UNIQUE,
    title       TEXT NOT NULL UNIQUE,
    description TEXT NOT NULL,
    icon_path   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS user_achievements(                   --Таблица достижений пользователей
    user_id         INTEGER NOT NULL,
    achievement_id  INTEGER NOT NULL,
    obtained_at     TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (user_id, achievement_id),
    FOREIGN KEY (user_id) REFERENCES users(id)  ON DELETE CASCADE,
    FOREIGN KEY (achievement_id) REFERENCES achievements(id) ON DELETE RESTRICT
);