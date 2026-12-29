# External Model Development Pipeline

This directory documents maintainer/release work only. Model training is **not** a KACS OS feature. Do not build a user-facing Training Lab, dataset manager, teacher-model UI, or training dashboard.

Pipeline: teacher selection → licensed dataset preparation → supervised fine-tuning/distillation → held-out evaluation → quantization/conversion if compatible → provenance/hash verification → ISO packaging.

Teacher model and training toolchain are not included in the OS image. Only approved student artifacts may be packaged.
