\set ON_ERROR_STOP on
SELECT to_regclass('otterpost.migrations') IS NULL AS legacy \gset
\if :legacy
\else
SELECT max(version)<12 AS legacy FROM otterpost.migrations \gset
\endif
\if :legacy
\ir local.sql
\endif
\ir otto.sql
-- Keep existing keys when rerunning migrations with either runtime still up.
\set needs_keys `if test -s /keys/vendor && test -s /keys/signing; then echo false; else echo true; fi`
-- App-to-vendor key and signing secret. Never mount these in the worker.
\if :needs_keys
\copy (SELECT gen_random_uuid()::text || gen_random_uuid()::text) TO '/keys/vendor'
\copy (SELECT gen_random_uuid()::text || gen_random_uuid()::text) TO '/keys/signing'
\endif

-- The portal wakes Otto with this one. It gives the worker no access to the portal or Logistics.
\set needs_worker `if test -s /worker/events; then echo false; else echo true; fi`
\if :needs_worker
\copy (SELECT gen_random_uuid()::text || gen_random_uuid()::text) TO '/worker/events'
\endif
\ir cutover.sql
