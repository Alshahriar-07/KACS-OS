# Agent Execution and Verification

Cycle: understand goal → structured plan → authorization/scope check → choose tool → validate arguments → execute under limits → collect output → verify result → replan or stop → report.

Simple deterministic tasks should use direct handlers. Complex tasks may use model planning. Parallelize only independent bounded tasks. Tool output is evidence; model interpretation is not proof. Record errors and uncertainty.
