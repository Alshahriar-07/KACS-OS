# Model Manager and Inference

## Planned profiles
- Lite: Qwen3.5 2B family candidate for lower-resource systems.
- Pro: Qwen3.5 4B family candidate for systems with more available memory/compute.

Exact Hugging Face repository revision, license, model architecture, tokenizer, quantization, context length, and runtime compatibility are release blockers until verified. Do not assume a model is compatible with GGUF or llama.cpp based only on its name.

## Runtime requirements
- User-selectable model profile.
- Hardware-aware recommendation, never forced selection.
- CPU and supported GPU backend detection.
- Download/verification if artifacts are not bundled.
- Model integrity hashes and provenance.
- Context and memory limits.
- Clear performance and failure states.

The models are intended to be packaged into the ISO only after size, licensing, compatibility, and benchmark validation.
