# Qwen3-Next-FP8 Container Exit — Full Verification Pattern

## Session: 2026-07-29

### What was checked

The `vllm-qwen3-next-fp8` container had exited ~16 hours ago with code 0. This was part of a scheduled health check — no user-facing issue, just verifying no active benchmarks or failed downloads.

### Verification sequence that worked

```bash
# 1. Check active processes (none expected)
ps aux | grep -E 'model_bench|benchmark' | grep -v grep

# 2. Check Docker containers
docker ps --filter 'status=running' --format 'table {{.Names}}\t{{.Status}}\t{{.Command}}'

# 3. Read all .log files in /home/$SPARK_USER/ for completion markers
ls -lt /home/$SPARK_USER/*.log
# Then: cat each log, grep for DOWNLOADED, grep for ERROR/FAILED

# 4. Verify cache inside containers (not host)
docker exec vllm-spark ls /root/.cache/huggingface/hub/
docker exec vllm-spark find /root/.cache/huggingface/hub -maxdepth 1 -type d

# 5. Check container health via logs
docker logs --tail 30 vllm-spark

# 6. Identify clean exits vs crashes
docker ps -a --filter name=vllm --format '{{.Names}} status={{.Status}}'
# Clean: Exited (0) — compare with Exited (1) or Exited (error)
```

### Key insight: verify from inside Docker

The HF cache is bind-mounted but the **model blobs live in the Docker image layer**. `ls /home/$SPARK_USER/.cache/` on the host returned nothing because the path is inside the container. Always use `docker exec` for cache verification on Spark.

### Log completion markers to look for

| Marker | Meaning |
|--------|---------|
| `DOWNLOADED /path/to/snapshot` + `SIZE=XGB` | Download completed successfully |
| `Fetching N files: 100%` | All files fetched |
| `Shutdown initiated` + `Shutdown complete` | Clean container exit |
| `Exit (0)` | Clean exit, no error |
| `RuntimeError` / `Traceback` | Container crashed or script failed |
| `WARNING: Could not verify download location` | Script completed but couldn't verify |

### Log files on Spark

| File | Model | Status (as of Jul 29) |
|------|-------|----------------------|
| `qwen3next_fp8_download.log` | Qwen3-Next-80B-A3B-Instruct-FP8 (82GB) | ✅ Complete |
| `llama33_download2.log` | Llama-3.3-70B-Instruct (282GB) | ✅ Log complete, cache verified empty |
| `setup_mellum2.log` | JetBrains/Mellum2-12B-A2.5B-Instruct | ⚠️ Download script error, weights cached |
| `llama_download.log` | Llama-3-70B | ⚠️ Cached, incomplete |
| `llama33_download.log` | Llama-3.3-70B | ⚠️ Cached, incomplete |
| `hermes_download.log` | Hermes-4.3-36B | ⚠️ Cached, incomplete |
