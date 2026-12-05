# PROMPTS.md

Entry 1 - Sat 5 Dec - Wrong stack in the starter

1.What I asked: I asked an AI to set up the starting project for TrustVault.
2.What the AI gave me: a FastAPI backend in backend/ with config.py, database.py, main.py
3.What was wrong: why it didn't fit the challenge: FastAPI returns JSON for a separate frontend, but I'm building Flask with server-rendered pages. Also I hadn't written it and couldn't explain it.
4.What I did: removed backend/ in commit 3954cad, kept the history, rebuilding by hand in Flask
5.How I noticed: 4th december i was planning how should i begin this , and after giving the prompt, I found various errors such as my identity was kept as your name , and after viewing the backend structure i removed it

Entry 2 - Sat 5 Dec - Git identity placeholders
(important)1.What went wrong: my first two commits show the author "Your Name" because Git was configured with placeholder values `Your Name` / `you@example.com`, copied from an example.
2.What I did: I changed them to my real name and GitHub noreply email globally. I did NOT rewrite old commits, because that would be altering history.
3.Second mistake:After setting my identity I copied the example noreply email from the google without replacing the placeholder number with my real GitHub ID. I noticed after commiting it . I fixed it by looking up my real ID at api.github.com/users/akshay0524.
