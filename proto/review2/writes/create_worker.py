import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pkwrites import create_excl, create_link
who, mode, d, n, start = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), float(sys.argv[5])
while time.time() < start: pass
won = []
for i in range(n):
    p = os.path.join(d, f"n{i}.md"); data = (who * 100).encode()
    try:
        if mode == "excl": create_excl(p, data)
        elif mode == "link": create_link(p, data, os.path.join(d, f".t-{who}-{i}"))
        else:                       # naive exists-check then write
            if not os.path.exists(p):
                with open(p, "wb") as f: f.write(data)
            else: raise FileExistsError
        won.append(i)
    except FileExistsError:
        pass
print(",".join(map(str, won)))
