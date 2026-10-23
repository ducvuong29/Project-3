A Windows Task Scheduler task `RAG-Warm-Ping` is ACTIVE on this machine (created 2026-10-22 during story 1.1, owner-approved).

- Purpose: keep the free-tier Supabase `dev` project and the Qdrant Cloud free cluster from pausing (~1 week of inactivity triggers pause).
- Runs every 2 days: `C:\Users\PC\AppData\Local\Python\pythoncore-3.14-64\python.exe F:\RAG\_bmad-output\implementation-artifacts\story-1-1\wake\warm_ping.py`
- The script pings Supabase dev `/auth/v1/health` and Qdrant `/collections` using credentials from the gitignored `story-1-1/.env.story-1-1.local`, and appends one line per run to `story-1-1/wake/warm_ping.log` (gitignored).
- Runs only while the machine is on AND the user is logged into Windows (default Task Scheduler setting, no admin rights).
- Documented in `_bmad-output/implementation-artifacts/story-1-1/runbook.md` §7 (register) and `checklist.md` row NP-02; the GCP Cloud Scheduler equivalent (NP-01) remains deferred to the demo phase.
- Owner explicitly asked to record this so a future session can disable it on request. To stop: `schtasks /end /tn RAG-Warm-Ping` then `schtasks /delete /tn RAG-Warm-Ping /f`. Do NOT disable unless the owner asks.
