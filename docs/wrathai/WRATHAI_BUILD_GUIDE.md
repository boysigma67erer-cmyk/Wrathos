# Building and running WrathAI

Requirements: Python 3.9+ (stdlib only), a `llama-server` binary from llama.cpp, about 3 GB free RAM and 2 GB disk for the model.

## 1. Build llama-server (exactly what CI does; works on x86-64 Ubuntu 24.04)
```sh
sudo apt-get install -y cmake build-essential git
git init llama.cpp && cd llama.cpp
git remote add origin https://github.com/ggml-org/llama.cpp
git fetch --depth 1 origin e43fe3ba5c48839c749b328a44ea35cd85ce93df     # release b13190, MIT license
git checkout --detach FETCH_HEAD
cmake -B build -DCMAKE_BUILD_TYPE=Release -DGGML_NATIVE=OFF -DLLAMA_CURL=OFF
cmake --build build --target llama-server -j"$(nproc)"
```
`GGML_NATIVE=OFF` builds a portable binary (slower than a `-march=native` build). Drop it for a faster build tuned to your own CPU.

## 2. Install the model and chat
```sh
export WRATHAI_LLAMA_SERVER=$PWD/build/bin/llama-server
python3 -m wrathai doctor                      # device, runtime and model check
python3 -m wrathai models install qwen3-1.7b-q4_k_m   # asks first; SHA-256 verified
python3 -m wrathai ask "What does a kernel do?"
python3 -m wrathai chat                        # /reset /think on|off /stats /quit
python3 -m wrathai bench --runs 3 --out bench.json
```
`WRATHAI_HOME` changes where models and logs live (default `~/.local/share/wrathai`).

## Android / Termux
**Untested.** llama.cpp documents Android builds upstream, but no WrathAI run on a phone has been done, so no
instructions are given here that have not been verified. A first phone report goes in `docs/DEVICE_COMPATIBILITY.md`.
