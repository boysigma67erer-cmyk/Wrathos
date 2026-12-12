# SPDX-License-Identifier: GPL-2.0-or-later
"""WrathAI: a local-first AI assistant core for WrathOS (stdlib only, runs on Linux, Termux and CI).

It drives a real inference runtime (llama.cpp's `llama-server`, bound to 127.0.0.1) with real GGUF models.
There is no mock mode: if the runtime or a model is missing, commands say so and fail.
"""
__version__ = "0.1.0"
