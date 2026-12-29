# Training and Evaluation Strategy

Training is an external development activity. Do not expose training controls in the KACS desktop.

## Evaluation dimensions
- Structured tool-call validity.
- Planning quality and completion rate on benign test tasks.
- Scope and permission compliance.
- Robustness to prompt injection and untrusted web content.
- Factual calibration and uncertainty.
- Recovery from tool errors and cancellation.
- Latency, RAM/VRAM use, and context behavior across supported hardware.

Keep a held-out evaluation set. Record dataset sources, licenses, transformations, teacher revision, training configuration, model hashes, and evaluation results. Never treat a high benchmark score as proof of safe autonomy.
