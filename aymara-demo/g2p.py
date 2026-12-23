"""Run g2p.js through node so the build and the page share one set of rules."""
import json, subprocess
def _js(expr):
    src = open('g2p.js').read() + f'\nconsole.log(JSON.stringify({expr}))'
    return json.loads(subprocess.run(['node', '-e', src], capture_output=True, text=True, check=True).stdout)
EXAMPLES = _js('EXAMPLES')
def phones(word): return _js(f'g2p({json.dumps(word)}).phones')
