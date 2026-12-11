import importlib
# Re-export the backend models module under the name __init__ for test compatibility
__init__ = importlib.import_module('backend.app.models')
# Also expose key symbols at package level for convenience
Base = __init__.Base
User = __init__.User
Job = __init__.Job
Application = __init__.Application
