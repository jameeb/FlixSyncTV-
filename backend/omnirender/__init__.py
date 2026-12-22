"""OmniRender: one render system, two separate production environments (Lite and Core).

policy.py   who may use which mode, and what each mode allows            manager.py  jobs, queues, leases, retries, recovery
store.py    files, walled off per mode and per job                       engines.py  the interface a renderer plugs into
worker.py   the program that runs on a render machine                    ../routes/omnirender_routes.py  the web addresses
It renders and finishes pictures. It does not replace, change or load the CreatorOne video model."""
