# PROMPTS.md

Where the AI was wrong while I built TrustVault, how I noticed, and what I did about it.

## Entry 1 - Fri 4 Dec - Wrong stack in the AI starter

- **What the AI gave me:** A FastAPI backend in `backend/` (`config.py`, `database.py`, `main.py`).
- **What was wrong:** I wanted Flask with server-rendered pages. The AI built a separate FastAPI backend, which was not the stack I was asked to use.
- **How I noticed:** I looked through the generated `backend/` and saw it was built around FastAPI.
- **What I did about it:** I removed it in commit `3954cad` and rebuilt the starter by hand in Flask, so I could explain every file. I did not rewrite the Git history.
- **What I learned:** Check the generated code against the required stack before building on it.

## Entry 2 - Fri 4 Dec - Placeholder number in a Git email example

- **What the AI gave me:** A GitHub noreply email example containing the number `12345678`.
- **What was wrong:** The number was a placeholder, and I used it as it was.
- **How I noticed:** My next commit showed the wrong email. I checked `api.github.com/users/akshay0524` and found my real GitHub ID.
- **What I did about it:** I corrected my Git email. I did not rewrite the old commits.
- **What I learned:** Check the placeholders in example commands before using them.

## Entry 3 - The AI said `.env` was missing from `.gitignore`

- **What the AI said:** That `.env` was not in my `.gitignore`.
- **What was wrong:** It was already there. The AI had not checked the file.
- **How I noticed:** I opened `.gitignore` myself.
- **What I did about it:** I made no change.
- **What I learned:** Check the real file before accepting a claim about it.

## Entry 4 - The AI guessed the cause of the Neon connection error

- **What the AI said:** The database connection error was probably unstable Wi-Fi.
- **What was wrong:** The cause was DNS. My ISP's DNS would not resolve the Neon hostname.
- **How I noticed:** The terminal showed `failed to resolve host` with `errno 11001`, and the connection worked as soon as I switched to my phone's hotspot.
- **What I did about it:** I used the hotspot, or other DNS servers, when the problem came back.
- **What I learned:** Read the actual error and test each possible cause, instead of accepting a guess.

## Entry 5 - The AI forgot to tell me to create `login.html`

- **What the AI said:** It guided me through the login route but never told me to create the template.
- **What was wrong:** The route rendered a template that did not exist.
- **How I noticed:** Opening the login page gave a `TemplateNotFound` error.
- **What I did about it:** I created `login.html`.
- **What I learned:** A route and its template must exist together.

## Entry 6 - The AI's signup test skeleton missed the `confirm` field

- **What the AI gave me:** A test skeleton for signup that did not send the `confirm` field.
- **What was wrong:** The real signup form needs `confirm`, so signup would have failed validation.
- **How I noticed:** I ran `Select-String` on `test_auth.py`. The output showed that the signup helper sends `confirm`, and the AI then admitted its skeleton had left it out.
- **What I did about it:** I added the field. The test never ran in its wrong form.
- **What I learned:** Copy test data from the real helpers and forms, not from assumptions.

## Entry 7 - The AI's delete route missed the `uuid:` converter

- **What the AI gave me:** A delete route written as `/documents/<doc_id>/delete`.
- **What was wrong:** Every other document route uses `<uuid:doc_id>`.
- **How I noticed:** I pasted my `documents.py` and asked "do I need to change anything?". The AI compared it and found the difference.
- **What I did about it:** I changed it to `<uuid:doc_id>`.
- **What I learned:** Keep route patterns consistent. A plain string id might crash `db.session.get` instead of returning a 404, but I did not test that.
