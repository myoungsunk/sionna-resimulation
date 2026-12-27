"""V4, V5 장면. 원본 cache/scene_f6 을 복사해 기둥 돌출을 없앤다."""
import json, hashlib, shutil
from pathlib import Path
R = Path(__file__).resolve().parents[1]; S = R/'cache/scene_f6'; sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
def edit(p, f, n):
    """꼭짓점 줄마다 f(x, y) 를 적용한다. n = 바뀌어야 할 줄 수"""
    h, b = p.read_text().split('end_header\n'); k = int(h.split('element vertex ')[1].split()[0]); L = b.splitlines(); c = 0
    for i in range(k): x, y, z = L[i].split(); a = f(x, y); c += a != (x, y); L[i] = ' '.join((*a, z))
    assert c == n, (p.name, c); p.write_text(h+'end_header\n'+'\n'.join(L)+'\n', newline='\n')
L = []
for v in ('V4', 'V5'):
    d = R/f'scenes/{v}/scene_f6'; assert not d.exists(); shutil.copytree(S, d); spec = json.loads((d/'SCENE.json').read_bytes()); drop = ['left_01', 'left_02', 'right_06', 'right_07', 'right_08', 'right_09']
    for n in drop: (d/f'{n}.ply').unlink()
    edit(d/'left_00.ply', lambda x, y: ('4.85' if x == '5.8' else x, y), 2); edit(d/'left_03.ply', lambda x, y: (x, '0.99' if y == '0.89' else y), 2); edit(d/'right_10.ply', lambda x, y: ('4.65' if x == '5.8' else x, y), 2)
    for n in ('floor', 'ceiling'): edit(d/f'{n}.ply', lambda x, y: (x, {'0.89': '0.99', '-0.91': '-0.99'}.get(y, y)), 4)
    B = [b for b in spec['material_bindings'] if b['object'] not in drop]
    for b in B:
        b['sha256'] = sha(d/b['ply'])
        if v == 'V5' and b['object'] == 'left_04': b.update(itu_type='glass', thickness_m=.012)
    spec['material_bindings'] = B; spec['variant'] = v; M = spec['map']; a, r = M['left_wall_xy_m'], M['right_wall_xy_m']
    M['left_wall_xy_m'] = a[:4]+[[4.85, .99], [11, .99]]; M['right_wall_xy_m'] = [p for p in r if p not in ([4.85, -.99], [4.85, -.91], [5.8, -.91], [5.8, -.99])]
    M['floor_strips_m'] = [[4.85, 5.8, -.99, .99] if s[:2] == [4.85, 5.8] else s for s in M['floor_strips_m']]; print(v, M['left_wall_xy_m'], M['right_wall_xy_m'], len(B)); (d/'SCENE.json').write_text(json.dumps(spec, indent=2)+'\n', newline='\n')
(R/'out/scene_sha256.txt').write_text(''.join(f'{sha(p)}  {p.relative_to(R).as_posix()}\n' for p in sorted((R/'scenes').rglob('*')) if p.is_file()), newline='\n')
