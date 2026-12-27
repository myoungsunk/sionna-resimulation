"""서버 원본 장면(cache/scene_f6)을 읽어 scenes/V0~V3/scene_f6 를 만든다. 원본은 고치지 않는다."""
import json, hashlib, shutil
from pathlib import Path
R = Path(__file__).resolve().parents[1]; S = R/'cache/scene_f6'; sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
X, W, Z, Y = 5.3564, .3, 1.83, (-.91, .89); PILLAR = ['left_01', 'left_02', 'left_03', 'right_07', 'right_08', 'right_09']; DOOR = ['left_04']
HEAD = (S/'left_02.ply').read_text().split('end_header')[0]+'end_header\n'
BEAM = HEAD+''.join(f'{x:.10g} {y:.10g} {Z}\n' for x, y in ((X-W/2, Y[0]), (X+W/2, Y[0]), (X+W/2, Y[1]), (X-W/2, Y[1])))+'3 0 1 2\n3 0 2 3\n'
L = []
for v, beam, pillar, door in (('V0', None, None, None), ('V1', 'metal', None, None), ('V2', 'wood', None, None), ('V3', 'metal', 'metal', 'glass')):
    d = R/f'scenes/{v}/scene_f6'; assert not d.exists(); shutil.copytree(S, d); spec = json.loads((d/'SCENE.json').read_bytes()); m = {b['object']: b for b in spec['material_bindings']}; assert all(sha(d/b['ply']) == b['sha256'] for b in m.values())
    for n in PILLAR*bool(pillar): m[n]['itu_type'] = pillar
    for n in DOOR*bool(door): m[n].update(itu_type=door, thickness_m=.012)
    if beam: (d/'beam.ply').write_text(BEAM, newline='\n'); spec['material_bindings'].append(dict(object='beam', ply='beam.ply', sha256=sha(d/'beam.ply'), itu_type=beam, thickness_m=.03))
    if v != 'V0': spec['variant'] = v; (d/'SCENE.json').write_text(json.dumps(spec, indent=2)+'\n', newline='\n')
    else: assert sha(d/'SCENE.json') == sha(S/'SCENE.json')
    L += [f'{sha(p)}  {p.relative_to(R).as_posix()}' for p in sorted(d.iterdir())]
(R/'out/scene_sha256.txt').write_text('\n'.join(L)+'\n', newline='\n'); print(BEAM[-140:]); print(len(L))
