\ir vendor/fixture.sql
\getenv enabled OTTO_ENABLED

\if :{?hosted}
-- Replace loopback credentials before the seed transaction can commit.
\getenv alex_hash ALEX_HASH
\getenv sam_hash SAM_HASH
\getenv dispatch_hash DISPATCH_HASH
UPDATE otterpost.accounts SET password_hash=CASE username
    WHEN 'alex' THEN :'alex_hash' WHEN 'sam' THEN :'sam_hash'
    WHEN 'dispatch' THEN :'dispatch_hash' END
WHERE username IN ('alex','sam','dispatch');
SELECT date_trunc('minute',clock_timestamp()) AS epoch \gset
UPDATE otterpost.workspaces SET clock_at=:'epoch';
UPDATE otterpost.shipments SET eta=:'epoch'::timestamptz+(eta-'2026-12-21 14:00+00'::timestamptz);
UPDATE otterpost.timeline SET occurred_at=:'epoch';
UPDATE otterpost.tracking SET next_poll_at=otterpost.next_poll(:'epoch');
\endif
