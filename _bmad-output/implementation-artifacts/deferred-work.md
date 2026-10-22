# Deferred Work

- source_spec: `_bmad-output/implementation-artifacts/spec-1-1-platform-provisioning-environments.md`
  summary: Sync planning docs to the built-in-email owner decision (epics.md E2 note + Story 1.5 email-assertion lines).
  evidence: Owner decision 2026-10-22 (Supabase built-in email on both projects) diverges from epics.md:404 (Mailtrap/Brevo/Resend) and 1.5's "exactly 1 confirmation email" integration assertion (epics.md:535,563). Editing planning docs requires owner approval; Story 1.5 needs the rework (or a sandbox inbox) decided before it starts.
- source_spec: `_bmad-output/implementation-artifacts/spec-1-1-platform-provisioning-environments.md`
  summary: Settle the Secret Manager topology — the epic AC says "each environment has its own Secret Manager" while runbook §5 uses one GCP project with dev-/prod-prefixed secret names.
  evidence: epics.md:421 vs runbook §5 (single project `rag-project3`, secrets `dev-eval-key` etc.). Decide at GCP provisioning time (demo phase): two GCP projects or prefixed names in one — then align runbook §5 and the spec Decisions.
- source_spec: `_bmad-output/implementation-artifacts/spec-1-1-platform-provisioning-environments.md`
  summary: Reconcile the Qdrant collection-naming grammar — epic AC 1.1 requires a dev__/test__ env prefix for every non-live collection, AD-9's examples (v1__fixed__word) are bare.
  evidence: epics.md:408 vs ARCHITECTURE-SPINE.md AD-9. Pre-existing planning-doc conflict; Epic 2 creates the first experiment collections, so the owner must settle the grammar before Story 2.2a.
- source_spec: `_bmad-output/implementation-artifacts/spec-1-1-platform-provisioning-environments.md`
  summary: Clean up sprint-status.yaml format issues (MM-DD-YYYY timestamps vs ISO 8601 convention, absolute machine-specific story_location, truncated story keys).
  evidence: Pre-existing generated file (bmad-sprint-planning output); not caused by this story. Cosmetic; fix when the sprint-status file is next regenerated or edited.
