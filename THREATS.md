# THREATS

How someone could attack TrustVault, how each attack is stopped, and which tests prove it.

## 1. Stolen database / password theft

- How it's stopped: Passwords are never stored. Only a scrypt hash (made with werkzeug) is stored; I checked in Neon that stored values start with `scrypt:`. A copied user table does not give the original passwords, although a weak password can still be guessed offline. Login gives the same error, "invalid username or password", for a wrong username and a wrong password.
- Tests: `test_signup_stores_hash_not_password`, `test_login_errors_are_generic`

## 2. Forged requests (CSRF)

- How it's stopped: Every form that changes data is a POST and carries a Flask-WTF CSRF token. A POST with no token or a forged token is rejected. Logout and delete are POST only, so opening their address in the browser gives 405. The session cookie is also SameSite=Lax.
- Tests: `test_post_without_token_is_rejected`, `test_post_with_forged_token_is_rejected`, `test_post_with_real_token_works`, `test_logout_get_is_not_allowed`

## 3. Opening or guessing someone else's document (G1)

- How it's stopped: Document ids are random UUIDs, so they cannot be guessed in order. Every document route goes through one function, `_load`, which calls the single `get_access` check. `get_access` reads the database fresh on every request and never remembers an earlier answer. If you have no access, the answer is 404, the same as for a document that does not exist, so a stranger cannot even tell whether a document exists. Logged-out visitors are redirected to the login page.
- Tests: `test_stranger_gets_404_on_view_and_download`, `test_guessed_id_gets_404`

## 4. Using an old link or id after revoke (G2)

- How it's stopped: There are no share tokens and no special links. Access is decided only by a row in the share table, which is read fresh from the database on every request. Revoke deletes that row, so the very next request, on any URL, gives 404, the same as a stranger.
- Tests: `test_revoked_share_fails_immediately`, `test_revoke_is_immediate_and_logged`

## 5. Going above your permission level (G3, G4)

- How it's stopped: `get_access` returns NONE, VIEW, DOWNLOAD or OWNER (an admin counts as full access). Download needs DOWNLOAD or higher, so a VIEW user gets 403. Share, revoke and delete each require OWNER, so a stranger or a shared user cannot do them, and an admin can. These actions are POST only.
- Tests: `test_view_share_cannot_download`, `test_download_user_cannot_share_or_revoke`, `test_stranger_cannot_share_or_revoke`, `test_stranger_cannot_delete`, `test_shared_user_cannot_delete`, `test_admin_can_delete_any_document`, `test_delete_get_not_allowed`

## 6. Malicious uploads

- How it's stopped: Uploads are limited to 5 MB. The filename goes through `secure_filename` and is kept only as a label, never used as a path. The type the browser claims is ignored. HTML uploads are stored as `application/octet-stream`. Every file response sends `X-Content-Type-Options: nosniff`, and downloads use `Content-Disposition: attachment`. Files that are not safe to display get a "no preview" page instead of being sent, so an uploaded HTML or script file never runs in the site's origin.
- Tests: `test_unpreviewable_type_is_not_sent_on_view`, `test_owner_can_view_and_download`, `test_html_upload_is_stored_as_octet_stream`, `test_html_upload_is_never_rendered_on_view`, `test_html_upload_downloads_as_attachment`, `test_oversize_upload_is_rejected`

## 7. Tampering with the audit log (G5)

- How it's stopped: Two layers. (1) Each audit row is written in the same transaction as the action it records, so there is exactly one row per action, never an action without a row or the other way round. (2) Each row stores the hash of the previous row, forming a chain. `verify_chain` recomputes it, so an edited row no longer matches its hash and a deleted row in the middle breaks the link. On top of that, a PostgreSQL trigger blocks UPDATE, DELETE and TRUNCATE on `audit_log`. The tests turn the trigger off on purpose to prove the chain still catches the change.
- Tests: `test_edited_row_is_detected`, `test_deleted_row_is_detected`, `test_trigger_blocks_update`, `test_trigger_blocks_delete`, `test_trigger_blocks_truncate`, `test_owner_can_delete_and_history_survives`

## 8. Someone becoming admin

- How it's stopped: Signup can never create an admin. The only way is the `create-admin` command, which reads `ADMIN_USERNAME` and `ADMIN_PASSWORD` from environment variables (password at least 12 characters). Those variables are not set on Render. The command refuses to promote an existing normal user, because a stranger could have signed up with that username before the admin did.
- Tests: `test_signup_cannot_make_admin`, `test_create_admin_command`, `test_create_admin_refuses_normal_user`, `test_create_admin_needs_env`

## 9. Reading the audit trail you shouldn't

- How it's stopped: The audit page needs login. An owner sees only rows for their own documents, a user who was only shared a document sees nothing of the owner's trail, and an admin sees everything plus the chain check. The page has no way to change data.
- Tests: `test_owner_sees_only_own_documents_trail`, `test_shared_user_does_not_see_owners_trail`, `test_admin_sees_everything_and_chain_status`, `test_audit_page_is_read_only`, `test_audit_page_requires_login`

## 10. Deleting a document to hide what happened

- How it's stopped: `audit_log.document_id` has no foreign key, so deleting a document cannot delete or change its history. The delete itself is logged in the same transaction. The owner still sees the history of a deleted document, because the page also matches the owner's own `upload` rows. Shares for the deleted document are removed.
- Tests: `test_owner_can_delete_and_history_survives`, `test_history_of_deleted_document_stays_visible_to_owner`, `test_delete_removes_shares`

## 11. Probing for other people's documents

- What is logged: Every denied attempt (a stranger, too low a level, or a guessed id) writes an `access_denied` row with who, which document id and when. The row does not record which operation was tried.
- The decision I made, and the trade-off: I chose to log denied attempts so an owner can see probing. The risk is that one user could fill the table with junk, so the cap is 20 per user per 10 minutes. Past the cap the request is still denied, but only Render's logs record it, and those are not tamper-evident.
- Tests: `test_stranger_denial_is_logged`, `test_too_low_level_denial_is_logged`, `test_guessed_id_denial_is_logged`, `test_flooding_is_capped_but_still_denied`, `test_owner_sees_probing_of_own_document_others_do_not`

## 12. Checks on my own live site

I attacked only my own site, using only my own accounts (`testuser`, `liveuser` and the admin).

- Logged out, `/documents`, `/audit`, `/upload` and a document URL all redirected to the login page.
- Logged in as `liveuser`, another user's `/view` and `/download` gave 404. A made-up id gave 404, and so did `/documents/hello/view`.
- After `testuser` shared a document with VIEW, `/view` opened and `/download` gave 403. After revoke, the same URLs gave 404.
- An `evil.html` containing `<script>alert(1)</script>` showed the "no preview" page, with no popup, and downloaded as a file.
- A wrong username and a wrong password gave the same message.
- A changed session cookie logged me out, typing `/logout` gave 405, and the admin saw "Chain check: intact".
- In the browser, the session cookie is HttpOnly, Secure and SameSite=Lax, and `/view` sends `nosniff` and `no-store`.
- In Neon, the audit rows matched what I did: one row per action, and failed logins wrote nothing.

## Other tests

The rest of the suite (about 75 tests in total) covers signup, login, uploads and the document lists.

## Known limitations

- A hash chain makes tampering visible, not impossible. Deleting only the newest rows would not be caught by the chain alone; that would need the latest hash stored somewhere outside the database.
- The app's database user could drop the trigger (my own test does exactly that), so the chain is the second layer of defence.
- The share audit row does not record whether it was VIEW or DOWNLOAD, and the denied row does not record which operation was tried.
- Denied attempts past the cap, and a revoke of a share that does not exist, are not in the audit table. Failed logins are not logged either.
- Viewing a file that has no preview still writes a `view` row, although no file bytes are sent.
- The share page says "No such user.", so a logged-in owner can check whether a username exists. Unknown usernames are also rejected slightly faster at login.
- Admin has full access, as the brief requires, so that account must only ever come from environment variables.
- Uploads are not scanned for malware.
- The chain uses plain SHA-256 with no secret key. Someone with database write access, who also bypassed the trigger, could edit a row and recompute every later hash, and `verify_chain` would still say "intact". A keyed hash (HMAC) or storing the latest hash outside the database would reduce this. I did not add it because it would invalidate the existing chain.
