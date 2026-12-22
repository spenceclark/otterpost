\set ON_ERROR_STOP on
\ir local.sql
\ir otto.sql
-- Keep existing keys when rerunning migrations with either runtime still up.
\set needs_keys `if test -s /keys/service && test -s /keys/events; then echo false; else echo true; fi`
-- Ephemeral per-stack capabilities. Only mounted by the two trusted services.
\if :needs_keys
\copy (SELECT gen_random_uuid()::text || gen_random_uuid()::text) TO '/keys/service'
\copy (SELECT gen_random_uuid()::text || gen_random_uuid()::text) TO '/keys/events'
\endif
-- The refund fixture has no access to the event or service capabilities.
\set needs_peer `if test -s /peer/refund; then echo false; else echo true; fi`
\if :needs_peer
\copy (SELECT gen_random_uuid()::text || gen_random_uuid()::text) TO '/peer/refund'
\endif
