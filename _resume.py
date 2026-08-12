import pathlib, importlib.util, sys
spec = importlib.util.spec_from_file_location("mk", "make_screen_code.py")
mk = importlib.util.module_from_spec(spec); spec.loader.exec_module.__self__ if False else None
sys.modules["mk"] = mk; spec.loader.exec_module(mk) if False else None
