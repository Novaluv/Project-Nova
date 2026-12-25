# Nova project maintenance

After every project update, run `python backup_nova.py` from the project folder. Verify that it reports a successful backup. The latest ZIP is stored in the user's Downloads folder by default. Keep dated recovery backups intact. If backup creation fails, report the failure and preserve the previous backup.

The backup includes project source, local data and checkpoints. It excludes the Python virtual environment and generated caches. External model caches may need to be downloaded again during recovery.
