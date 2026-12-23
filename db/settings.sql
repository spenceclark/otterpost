\getenv principal SERVICE_ID
\getenv display SERVICE_NAME
\getenv endpoint SUBSCRIBER_URL
\getenv excluded EXCLUDED_EVENTS
\if :{?hosted}
\getenv access VENDOR_TOKEN
\getenv signing SUBSCRIPTION_SECRET
\else
\set access `cat /keys/vendor`
\set signing `cat /keys/signing`
\endif
\set suspended false
