import sys

from . import service as I

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "reset":
        print(I.reset())
    elif cmd == "status":
        print(I.status_line())
    else:
        print("use: python -m src.intake reset | status")
        sys.exit(2)
