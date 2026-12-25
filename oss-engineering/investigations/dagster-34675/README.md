# dagster-34675 scripts

Upstream: dagster-io/dagster @ 23a6e44cd7c661708ba69044b86fc8af59edff3a, Python 3.13.18. The machine is shared, so CPU times are indicative.
Work was done in a private copy of `python_modules/` (not the shared clone), installed editable.

    uv venv --python 3.13 /home/user/venvs/dagster-34675 && . /home/user/venvs/dagster-34675/bin/activate
    # from a copy of python_modules (keep the directory named python_modules):
    uv pip install --no-sources -e ./libraries/dagster-shared -e ./dagster-pipes -e "./dagster[test]" \
      -e ./dagster-graphql -e ./dagster-webserver -e ./dagster-test -e ./libraries/create-dagster \
      -e ./libraries/dagster-dg-core -e ./libraries/dagster-dg-cli -e ./libraries/dagster-cloud-cli -e ./libraries/dagster-rest-resources

    python bench_deserialize.py out.json              # per-policy cost and op counts (counts vanish with option_a.patch)
    N=200 KIND=cron CRON="0 6,12 * * *" python bench_refresh.py 2>/dev/null | grep refresh_cpu   # real gRPC code server + refresh_workspace(); KIND=none|time_window|cron
    python bench_construct.py                         # definition-load side, with and without a memo
    python leak_entries.py                            # croniter cache growth per deserialization
    python show_nondeterminism.py                     # accepted in Jan 2026, rejected on load in Feb 2026 (contrived cron)
    python exact_interval_prototype.py                # option B feasibility: 330 crons against the sampler
    git apply option_a.patch                          # prototype only; the human should write and own the real change
    # tests: copy test_option_a.py into dagster_tests/freshness_tests/, then from python_modules/dagster:
    pytest dagster_tests/freshness_tests dagster_tests/scheduler_tests/test_cron_string_iterator.py dagster_tests/daemon_tests/test_freshness_daemon.py

Results: master.json, option_a.json, refresh_master.csv, refresh_option_a.csv. test_option_a.py holds candidate regression tests.
