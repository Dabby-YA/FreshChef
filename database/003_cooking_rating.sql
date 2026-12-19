-- Batch 19：可選 1～5 星；既有紀錄維持 NULL（未評價）。
ALTER TABLE cooking_history ADD COLUMN rating SMALLINT NULL
    CONSTRAINT ck_cooking_history_rating CHECK (rating BETWEEN 1 AND 5);
