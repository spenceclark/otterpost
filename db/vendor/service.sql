-- Local configuration only. The standalone product needs no such subscription.
SET LOCAL search_path=otterpost;
INSERT INTO accounts(workspace_id,id,username,display_name,role,password_hash,permissions,suspended)
SELECT id, :'principal',:'username',:'display','service','!',
 :'permissions'::text[], :'suspended'::boolean
FROM workspaces WHERE id=:'workspace' ON CONFLICT DO NOTHING;
INSERT INTO access_tokens(workspace_id,account_id,token_hash,expires_at)
SELECT id,:'principal',sha256(convert_to(:'access','UTF8')),'infinity' FROM workspaces WHERE id=:'workspace' ON CONFLICT DO NOTHING;
INSERT INTO subscriptions AS sub(id,workspace_id,principal,endpoint,signing_key,excluded)
SELECT :'subscriber',id,:'principal',:'endpoint',:'signing',:'excluded'::text[] FROM workspaces WHERE id=:'workspace'
ON CONFLICT(id) DO UPDATE SET excluded=excluded.excluded,endpoint=excluded.endpoint,signing_key=excluded.signing_key;
