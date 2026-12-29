"""Backend application package."""


def __getattr__(name):
    if name == "ai_client":
        import importlib

        module = importlib.import_module("backend.ai_client")
        globals()[name] = module
        return module
    raise AttributeError(name)
