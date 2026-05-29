import time
from typing import Callable, Optional

def run_build(target: str, update_progress: Optional[Callable[[int, str], None]] = None) -> str:
    """
    Simulates a long-running build of a target folder or project.
    If update_progress callback is provided, it is invoked with (percentage, status_message).
    """
    steps = [
        (10, "Scanning files in workspace..."),
        (25, "Resolving external dependencies..."),
        (45, "Compiling source code files..."),
        (65, "Linking binary objects..."),
        (85, "Running compiler optimizations..."),
        (95, "Running post-build test checks..."),
        (100, "Build succeeded! Manifest generated.")
    ]
    
    for pct, msg in steps:
        if update_progress:
            update_progress(pct, msg)
        time.sleep(0.8)  # total build time around 5.6s
        
    return f"Successfully built target '{target}'."
