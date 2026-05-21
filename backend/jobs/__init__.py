"""Scheduled refresh jobs.

Each job exposes a plain ``run()`` function with no scheduler-specific
dependencies, so the same function can be driven by the local APScheduler
(:mod:`backend.jobs.scheduler`) now and by an Azure Functions Timer trigger
later — see ``infrastructure/README.md``.
"""
