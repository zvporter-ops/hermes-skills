# Llama 3.3-70B-Instruct — False-Positive Download

## What happened (July 28, 2026)

`llama33_download2.log` showed:
```
Starting Llama 3.3 download authenticated...
Fetching 53 files: 100%|██████████| 53/53 [34:59<00:00, 39.60s/it]
DOWNLOADED /root/.cache/huggingface/hub/models--meta-llama--Llama-3.3-70B-Instruct/snapshots/6f6073b423013f6a7d4d9f39144961bfbfbc386b
SIZE=282.25GB
```

But **0 files** exist in the cache directory inside the Docker container or on the host.

## Root cause

The download script likely ran inside a Docker container that lacked `HUGGING_FACE_HUB_TOKEN`. Without auth, the HF Hub client:
1. May succeed at the "fetching" stage for certain file types (config files, tokenizer — some are public even for gated repos)
2. Fails silently or with truncated output on the actual model weight files
3. Prints the "DOWNLOADED" + SIZE line regardless of whether all files were written

The lock file `/home/$SPARK_USER/.cache/huggingface/hub/.locks/models--meta-llama--Llama-3.3-70B-Instruct` exists (created at 14:05 Jul 28) from the first failed attempt. The container's env shows `HUGGING_FACE_HUB_TOKEN=` — empty.

## Lesson

**Never trust a "DOWNLOADED" log line without verifying the cache.** Always check `find -type f | wc -l` inside the container to confirm actual blob files exist. Compare the count with a known-good download (Qwen3-Next-FP8 had 18 blobs, Mellum2 had 16).
