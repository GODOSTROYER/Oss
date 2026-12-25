# tokenizers-2927 investigation scripts

Pinned upstream: huggingface/tokenizers b54f6462d17b09c387754d32fd86f51db597224e (1.0.2-dev.0). rustc 1.97.0, glibc 2.39, Linux x86_64.

- `heapattr/`: Rust program. Wraps the global allocator, reports live and peak requested bytes (deterministic) next to RSS, and with `--sites` the file:line of every allocation of 64 KiB or more still held after the long encode. `--sites` adds its own symbol-cache memory, so take totals from a run without it.
- `cost/`: Rust program. CPU time, minor page faults and an id digest for repeated encodes. Run under callgrind for instruction counts.
- `py_rss.py`: RSS for the published wheels (0.x and 1.x API).
- `prototype-optionA.patch`: LOCAL EXPERIMENT ONLY, written by an AI agent. Not submitted, not for submission as is. Apply inside `<clone>/tokenizers` with `git apply`.

Commands (`WORK` = any scratch directory, `CLONE` = the upstream clone, `DATA` = fixtures):

    # fixtures
    curl -sSL -o $DATA/gpt2.json     https://huggingface.co/openai-community/gpt2/resolve/main/tokenizer.json
    curl -sSL -o $DATA/llama2.json   https://huggingface.co/hf-internal-testing/llama-tokenizer/resolve/main/tokenizer.json
    curl -sSL -o $DATA/llama3.json   https://huggingface.co/NousResearch/Meta-Llama-3-8B/resolve/main/tokenizer.json
    curl -sSL -o $DATA/bert.json     https://huggingface.co/google-bert/bert-base-uncased/resolve/main/tokenizer.json
    curl -sSL -o $DATA/t5.json       https://huggingface.co/google-t5/t5-small/resolve/main/tokenizer.json
    curl -sSL -o $DATA/xlmr.json     https://huggingface.co/FacebookAI/xlm-roberta-base/resolve/main/tokenizer.json
    curl -sSL -o $DATA/dnabert2.json https://huggingface.co/zhihan1996/DNABERT-2-117M/resolve/main/tokenizer.json
    curl -sSL -o $DATA/big.txt       https://huggingface.co/datasets/hf-internal-testing/tokenizers-test-data/resolve/d6602dc1b50ec5ebf37c4ba0787d5e166c538222/big.txt

    # build (copy the crate out first, then point it at the clone or at a patched copy)
    cp -r heapattr $WORK/ && sed -i "s#@SRC@#$CLONE/tokenizers#" $WORK/heapattr/Cargo.toml
    (cd $WORK/heapattr && cargo build --release -j2)      # same for cost/

    # reproduce, attribute
    heapattr tiny a 6291456 1            # the issue
    heapattr tiny a 6291456 4            # the issue, four threads
    heapattr tiny a 6291456 1 --sites
    heapattr $DATA/llama2.json file:$DATA/big.txt 6291456 1 [--sites]

    # cost of a policy: run for main and for a patched copy, compare digest= too
    cost $DATA/gpt2.json $DATA/big.txt 6000000 8
    valgrind --tool=callgrind --callgrind-out-file=/dev/null cost $DATA/gpt2.json $DATA/big.txt 1 100000

    # published wheels
    uv venv -p 3.13 V && uv pip install -p V/bin/python tokenizers==1.0.1 && V/bin/python py_rss.py $DATA/llama2.json $DATA/big.txt 6000000

    # tests with the patch
    CARGO_PROFILE_TEST_OPT_LEVEL=2 cargo test -p tk-encode --all-features --lib -j2
