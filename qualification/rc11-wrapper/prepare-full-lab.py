"""Derive a disposable synthetic two-peer lab; no production enrollment or pin changes."""
from pathlib import Path
import subprocess
import sys

module, harness, output = map(Path, sys.argv[1:])
# Reuse the already-qualified scratch module preparation. Replace only the
# no-enrollment test harness with the full isolated synthetic fixture.
subprocess.run([sys.executable, str(Path(__file__).with_name("prepare-lab.py")), str(module), str(harness), str(output)], check=True)
src = harness.read_text()
assert '[ "${GITHUB_ACTIONS:-}" = true ] && [ "${RUNNER_ENVIRONMENT:-}" = github-hosted ]' in src
assert 'trap cleanup EXIT' in src
assert 'origin=https://mesh.example.net' in src
assert 'test -z "$(ip -n "$mgmt" route show default)"' in src
assert 'ip netns exec "$mgmt" sysctl -q -w net.ipv4.ip_forward=0' in src
old='test -z "$(ip -n "$mgmt" route show default)"'
assert src.count(old)==1
src=src.replace(old,old+'\ntest -z "$(ip -n "$mgmt" -6 route show default)"\ntest "$(ip netns exec "$mgmt" sysctl -n net.ipv4.ip_forward)" = 0')
old='install -d -m 700 "$fixture/artifacts"\ninstall -m700 "$client" "$fixture/artifacts/netbird"'
assert src.count(old)==1
src=src.replace(old,'python3 "$4" "$fixture" "$client" "$module"')
old="print('MANAGER_START_DIAGNOSTIC',line[:350])"
assert src.count(old)==1
src=src.replace(old,"print('MANAGER_START_DIAGNOSTIC_PRESENT')")
old="journalctl -u \"$ns.service\" --no-pager -n 20 | grep -E 'FIXED_RUNTIME|Failed|guard.py|Traceback|Error' || true"
assert src.count(old)==1
src=src.replace(old,"journalctl -u \"$ns.service\" --no-pager -n 20 | grep -q 'FIXED_RUNTIME_ACTUAL_TLS_AND_EGRESS_GUARD_PASS' && echo WRAPPER_TLS_EGRESS_GUARD_PASS || true")
assert 'runtime "$ns" join' in src
assert 'ACTUAL_TWO_UNIQUE_SETUP_KEY_REGISTRATIONS_PASS' in src
assert 'ACTUAL_CUSTOM_CLIENT_CGROUP_FULL_LIFECYCLE_PASS' in src
(output / "synthetic-lifecycle-proof.sh").write_text(src)
