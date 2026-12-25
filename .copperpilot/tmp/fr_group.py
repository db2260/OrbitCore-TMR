import subprocess, sys, json

SHORT = r'C:\Users\test1\OneDrive\Desktop\BOLTZM~1\ORBITC~1'
KICAD_PY = r'C:\Users\test1\AppData\Local\Programs\KiCad\10.0\bin\python.exe'
KICAD_CLI = r'C:\Users\test1\AppData\Local\Programs\KiCad\10.0\bin\kicad-cli.exe'
PCB = '.copperpilot/tmp/staging/orbitcore-pcb-01/candidate/OrbitCore-TMR.kicad_pcb'

nets = sys.argv[1]
passes = sys.argv[2] if len(sys.argv) > 2 else '25'
timeout = sys.argv[3] if len(sys.argv) > 3 else '240'

cmd = [
    KICAD_PY,
    '.copperpilot/skills/kicad_autorouter/main.py',
    'route',
    '--platform', 'win',
    '--project-dir', SHORT,
    '--pcb', PCB,
    '--jar-path', SHORT + r'\.copperpilot\skills\kicad_autorouter\cache\freerouting-2.2.4.jar',
    '--cache-dir', SHORT + r'\.copperpilot\skills\kicad_autorouter\cache',
    '--java-bin', 'java',
    '--nets', nets,
    '--max-passes', passes,
    '--timeout-sec', timeout,
    '--kicad-cli-path', KICAD_CLI,
    '--run-drc',
]
p = subprocess.run(cmd, capture_output=True, text=True)
txt = p.stdout
idx = txt.find('{')
if idx >= 0:
    # find matching JSON object
    depth = 0
    end = idx
    for i, ch in enumerate(txt[idx:], start=idx):
        if ch == '{': depth += 1
        elif ch == '}':
            depth -= 1
            if depth == 0:
                end = i + 1
                break
    try:
        data = json.loads(txt[idx:end])
        tel = data.get('freerouting_telemetry', {})
        ng = data.get('net_group', {})
        drc = data.get('drc_summary', {})
        print(json.dumps({
            'status': data.get('status'),
            'error': data.get('error', '')[:400] if data.get('error') else None,
            'decision': ng.get('decision'),
            'reason': ng.get('reason'),
            'started_unrouted': tel.get('started_unrouted'),
            'final_unrouted': tel.get('final_unrouted'),
            'total_passes': tel.get('total_passes'),
            'still_unconnected_nets': ng.get('drc_delta', {}).get('still_unconnected_nets'),
            'new_errors': ng.get('drc_delta', {}).get('new_errors'),
            'drc_unconnected_count': drc.get('unconnected_count'),
            'drc_violations': drc.get('violation_count'),
        }, indent=2))
    except Exception as e:
        print('JSON parse err:', e)
        print(txt[:1500])
else:
    print('STDOUT:', txt[:1500])
    print('STDERR:', p.stderr[:500])
