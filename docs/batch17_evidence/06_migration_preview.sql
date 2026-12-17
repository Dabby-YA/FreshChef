BEGIN;

-- Running upgrade 0001 -> 0002

-- Batch 17：四張附加表；不變更既有 29 表或回填歷史食譜。
CREATE TABLE cuisine_styles (
    code VARCHAR(32) PRIMARY KEY,
    name VARCHAR(40) NOT NULL UNIQUE,
    sort_order SMALLINT NOT NULL UNIQUE CHECK (sort_order > 0)
);

CREATE TABLE recipe_cuisines (
    recipe_id BIGINT NOT NULL REFERENCES recipes(id) ON DELETE CASCADE,
    cuisine_code VARCHAR(32) NOT NULL REFERENCES cuisine_styles(code) ON DELETE RESTRICT,
    PRIMARY KEY (recipe_id, cuisine_code)
);

CREATE INDEX ix_recipe_cuisines_cuisine_code ON recipe_cuisines (cuisine_code);

INSERT INTO cuisine_styles(code, name, sort_order) VALUES
    ('taiwanese', '台式', 1),
    ('chinese', '中式', 2),
    ('japanese', '日式', 3),
    ('korean', '韓式', 4),
    ('thai', '泰式', 5),
    ('vietnamese', '越式', 6),
    ('indian', '印度式', 7),
    ('italian', '義式', 8),
    ('french', '法式', 9),
    ('american', '美式', 10),
    ('mediterranean', '地中海式', 11),
    ('fusion', '融合料理', 12);

CREATE TABLE cooking_methods (
    code VARCHAR(32) PRIMARY KEY,
    name VARCHAR(40) NOT NULL UNIQUE,
    sort_order SMALLINT NOT NULL UNIQUE CHECK (sort_order > 0)
);

CREATE TABLE recipe_methods (
    recipe_id BIGINT NOT NULL REFERENCES recipes(id) ON DELETE CASCADE,
    method_code VARCHAR(32) NOT NULL REFERENCES cooking_methods(code) ON DELETE RESTRICT,
    PRIMARY KEY (recipe_id, method_code)
);

CREATE INDEX ix_recipe_methods_method_code ON recipe_methods (method_code);

INSERT INTO cooking_methods(code, name, sort_order) VALUES
    ('steam', '蒸', 1),
    ('boil', '煮', 2),
    ('stir_fry', '炒', 3),
    ('deep_fry', '炸', 4),
    ('pan_fry', '煎', 5),
    ('bake', '烤', 6),
    ('stew', '燉', 7),
    ('braise', '滷', 8),
    ('cold_mix', '涼拌', 9),
    ('air_fry', '氣炸', 10),
    ('sous_vide', '舒肥', 11),
    ('blanch', '汆燙', 12);

UPDATE alembic_version SET version_num='0002' WHERE alembic_version.version_num = '0001';

COMMIT;

