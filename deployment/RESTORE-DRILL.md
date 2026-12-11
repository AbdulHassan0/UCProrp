# Full-state restore drill — TEST only

CI job private-restore executes deployment/test_restore.py on a clean runner with a disposable PostgreSQL service. It seeds a synthetic completed case and TEST Phase 2 groups; takes SQLite operator and dedup/sandbox ledger backups, PostgreSQL custom dump, and retains document/ledger keys in a separate mode-0700 directory. Restore targets are separate paths/database. Exact table counts, SQLite integrity and foreign keys, ledger identity/duplicate controls, ciphertext/decryption, missing/wrong keys, restored private endpoint 401 and authenticated summary are checked. Any assertion/command failure fails CI.

## Actual recovery procedure (not executed)
1. Keep production disabled; isolate the host. Quiesce all writers and jobs, including pending action reservations; reconcile unknown outcomes without retrying delivery.
2. Record versions, checksums, encrypted backup inventory, counts and backup time privately. Back up operator SQLite via backup_local.py, all ledger tables via SQLite backup, and PostgreSQL via pg_dump. Preserve keys separately in approved encrypted escrow; never generate a replacement key for existing encrypted data. Store secrets outside the repo. Protect even non-document SQLite files/dumps at rest.
3. Restore to an isolated host/state path, verify checksums and permissions before service start, use the correct keys from escrow, verify row counts, decryption, duplicate reservation and auth. Test-only traffic. Compare records against the manifest and investigate mismatches; never overwrite the only backup.
4. Owner approval required for host cutover, key rotation, external traffic or activation. Keep old state protected until verified retention/disposal.

Still unverified: independent offsite encrypted backup, key escrow and retrieval on an owner-approved host, recovery time/objective, actual full Compose installation and end-to-end production data recovery. The clean-runner service restore tests state, not disaster recovery of a real host.
