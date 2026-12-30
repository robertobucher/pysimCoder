"""Write the route baseline of all old diagrams (run once, before wiring changes)."""
import json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
import harness as h

out = {}
for f in h.old_diagrams():
    try:
        w = h.load_window(f)
    except Exception as e:  # unloadable diagrams are skipped by the test too
        print('skip', f, e)
        continue
    out[os.path.relpath(f, h.ROOT)] = h.scene_routes(w.scene)
    w.hide()
json.dump(out, open(os.path.join(os.path.dirname(__file__), 'fixtures', 'routes_baseline.json'), 'w'), indent=1)
print(len(out), 'diagrams')
