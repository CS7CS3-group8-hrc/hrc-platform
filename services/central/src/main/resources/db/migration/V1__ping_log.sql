CREATE TABLE ping_log (
                          id             BIGSERIAL   PRIMARY KEY,
                          correlation_id TEXT        NOT NULL UNIQUE,
                          hospital_id    TEXT        NOT NULL,
                          target         TEXT        NOT NULL,
                          request_text   TEXT        NOT NULL,
                          status         TEXT        NOT NULL,      -- SENT / PingSaved / PingFailed / TIMEOUT
                          reply_message  TEXT,
                          created_at     TIMESTAMPTZ NOT NULL,
                          replied_at     TIMESTAMPTZ
);