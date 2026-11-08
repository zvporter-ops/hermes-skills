# Two-Spark cluster staging (TensorFold pair recipes)

Class: staging a TP2 pair recipe (e.g. DeepSeek-V4.1-Flash EXL3, GLM-5.3-Flash) on 2x DGX Sparks linked by ConnectX-7 rails. Verify live state before trusting ANY of this — sizes and revs move.

## What "prep done" looks like (verify, don't infer)
- HEAD and WORKER EACH hold a local copy of: checkpoint snapshot (EAQ pack ~220 G incl. model-00039-of-00039 vision shard — the only shard read at runtime), the two Engram-style tables (~190 G total, ~95 G each — unquantized, NOT in the quant pack, re-downloaded from the base checkpoint repo at its pinned rev), kit files + token map, and its OWN rank weight file (`rank0of2-<hash>.bin` / `rank1of2-...` ~99 G each, under `~/.cache/huggingface/tensorfold-dsv41/<rev>/rank-cache/` on head; mirrored locally on worker).
- A rank weight file is only USABLE at exact size+sha. Half a table is not resumable — hf writes a fresh temp per restart.
- Worker disk check: `df -h /` needs ~210–310 G free for the fileset; verify `mount.nfs` presence + `ping -M do -s 1472` MTU probe on both rails before choosing an NFS mode.

## The cross-host read problem (the wall that kills chains)
Workers read head's HF cache either via:
- **NFS volume (recipe default):** `type=nfs` docker volume, `addr=10.20.0.11` on rail 1, `nconnect=8,rw,vers=4.2` (rail 2 → `10.20.1.x`). Requires an NFS EXPORT on head: `echo '/home/$SPARK_USER/.cache/huggingface *(ro,no_subtree_check,no_root_squash)' >/etc/exports && systemctl start nfs-server` (sudo needed — ask user). "Do not start a competing server" in the README means: if one already exports the cache, reuse it; starting the first one is fine.
- **No-NFS local-copy (preferred if no root + faster):** rsync head→worker over a cable rail (~1 h), build rank1 ON WORKER with `tf-dsv41-rank-cache` (tool lives in `tools/rank-cache/`; run `--check` first), then set `NFS_VOLUME=<host path>` (bind, no driver), leave `HEAD_NFS_SERVER` empty, `PREPARE=0` in `scripts/local.sh`.

## Preflight traps
- `DRY_RUN=1 ./start.sh` NEVER touches volumes — its output is not evidence the mount path works.
- Volume creation SUCCEEDS even with no server listening; the failure appears at container start as "failed to mount local volume ... connection refused" = check head, not worker.
- A relaunch window (e.g. 25 or 65 min) shorter than one ~95 G table download at the link rate refetches from zero every fire — verify progress by two `du -sm` samples of the blobs dir, not by "process running".
- Launching either recipe STOPS the incumbent single-tenant model on :8888 and vice versa — that decision belongs to the user.
