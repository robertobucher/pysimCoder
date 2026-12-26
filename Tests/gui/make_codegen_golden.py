"""Write the codegen golden output (run once, on the code before the subsystem rework)."""
import json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
import codegen_cases as cc

out = {}
for name, build in sorted(cc.CASES.items()):
    if name in getattr(cc, 'EXCLUDED', ()):
        continue
    w = build()
    out[name] = cc.generate(w.scene)
    w.hide()
    print(name, 'FAILED' if out[name] is None else len(out[name]))
json.dump(out, open(os.path.join(os.path.dirname(__file__), 'fixtures', 'codegen_golden.json'), 'w'),
          indent=1, sort_keys=True)
print(len(out), 'cases')
