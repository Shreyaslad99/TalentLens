"""
Pre-download Qwen3-Embedding-0.6B and Qwen3-Reranker-0.6B to the HuggingFace cache.
Run once before starting the server so the first scoring request is fast.
"""
import sys

print("Downloading Qwen3-Embedding-0.6B ...", flush=True)
try:
    from transformers import AutoTokenizer, AutoModel
    AutoTokenizer.from_pretrained("Qwen/Qwen3-Embedding-0.6B", padding_side="left")
    AutoModel.from_pretrained("Qwen/Qwen3-Embedding-0.6B")
    print("  ✓ Embedding model cached", flush=True)
except Exception as e:
    print(f"  ✗ Embedding model failed: {e}", flush=True)
    sys.exit(1)

print("Downloading Qwen3-Reranker-0.6B ...", flush=True)
try:
    from transformers import AutoTokenizer, AutoModelForCausalLM
    AutoTokenizer.from_pretrained("Qwen/Qwen3-Reranker-0.6B", padding_side="left")
    AutoModelForCausalLM.from_pretrained("Qwen/Qwen3-Reranker-0.6B")
    print("  ✓ Reranker model cached", flush=True)
except Exception as e:
    print(f"  ✗ Reranker model failed: {e}", flush=True)
    sys.exit(1)

print("\nAll models downloaded. You can now start the server with SCORER_BACKEND=qwen.", flush=True)
