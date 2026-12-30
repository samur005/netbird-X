"""Prepare only temporary RC11 wrapper fixtures; never mutate production pins."""
from pathlib import Path
import sys
import re

module, harness, output = map(Path, sys.argv[1:])
output.mkdir(mode=0o700, exist_ok=False)
old = "849016d34b85a1989fd3afcb26911b0ca8e6a54b08acd340f56458f61d619e86"
new = "c483da5d65193d3eb4576907348fc9cf8f71751be4e1225e2bf886005c5a199e"
s = module.read_text()
assert s.count("CLIENT_SHA256 = '" + old + "'") == 1
assert s.count("CLIENT_ARTIFACT_RELEASE_VERIFIED = False") == 1
s = s.replace("CLIENT_SHA256 = '" + old + "'", "CLIENT_SHA256 = '" + new + "'")
s, n = re.subn(r"^CLIENT_SOURCE = '[0-9a-f]{40}'$", "CLIENT_SOURCE = '553c052f9e4ea4a726a59c501733a95cd180f473'", s, flags=re.M)
assert n == 1
s, n = re.subn(r"^CLIENT_UPSTREAM = '[0-9a-f]{40}'$", "CLIENT_UPSTREAM = '89700ee97a9bfa7c8ab9b8ea953b0a028834d7f5'", s, flags=re.M)
assert n == 1
(output / "ops_netbird_fixed_runtime.py").write_text(s)
print("LAB_ONLY_MODULE_PIN_UPDATED_RELEASE_GATE_REMAINS_FALSE")

src = harness.read_text()
boundary='flags=(--management-url "$origin"'
assert src.count(boundary)==1
src=src.split(boundary,1)[0]
start="    for peer in ('rwx-nb-p1','rwx-nb-p2'):\n"
end="elif op=='peers':\n"
assert src.count(start)==1 and src.count(end)==1
i=src.index(start); j=src.index(end,i)
src=src[:i]+src[j:]
old='install -d -m 700 "$fixture/artifacts"\ninstall -m700 "$client" "$fixture/artifacts/netbird"'
assert src.count(old)==1
src=src.replace(old,'python3 "$4" "$fixture" "$client" "$module"',1)
old="journalctl -u \"$ns.service\" --no-pager -n 20 | grep -E 'FIXED_RUNTIME|Failed|guard.py|Traceback|Error' || true"
assert src.count(old)==1
src=src.replace(old,"journalctl -u \"$ns.service\" --no-pager -n 20 | grep -q 'FIXED_RUNTIME_ACTUAL_TLS_AND_EGRESS_GUARD_PASS' && echo WRAPPER_TLS_EGRESS_GUARD_PASS || true",1)
old="print('MANAGER_START_DIAGNOSTIC',line[:350])"
assert src.count(old)==1
src=src.replace(old,"print('MANAGER_START_DIAGNOSTIC_PRESENT')",1)
assert 'trap cleanup EXIT' in src and 'runtime "$ns" activate' in src and 'runtime "$ns" join' not in src and 'setup-keys' not in src
src += r'''
test -z "$(ip -n "$mgmt" -6 route show default)"
test "$(ip netns exec "$mgmt" sysctl -n net.ipv4.ip_forward)" = 0
ip netns exec "$mgmt" python3 "$fixture/api.py" "$fixture" peers | python3 -c 'import json,sys; p=json.load(sys.stdin); assert len(p)==0; print("WRAPPER_PEERS_BEFORE_ROLLBACK",len(p))'
for ns in "$p1" "$p2"; do
  test ! -e "$fixture/$ns/setup.key"
  test -f "$fixture/$ns/owned/fixed/join-ready"
  test ! -L "$fixture/$ns/owned/fixed/join-ready"
  test "$(stat -c '%u:%a:%h' "$fixture/$ns/owned/fixed/join-ready")" = 0:600:1
  test ! -e "$fixture/$ns/owned/fixed/join-attempted"
  test ! -L "$fixture/$ns/owned/fixed/join-attempted"
  echo "ACTUAL_FRESH_JOIN_SEALED_UNUSED_PASS $ns"
  verify_peer_mounts "$ns" fixed
  ip -n "$ns" link show wt0 >/dev/null 2>&1 && exit 1
  ip netns exec "$ns" python3 "$fixture/snapshot.py" > "$fixture/$ns/activated"
  cmp "$fixture/$ns/before" "$fixture/$ns/activated"
done
for ns in "$p1" "$p2"; do
  runtime "$ns" rollback
  test ! -e "$fixture/$ns/owned/fixed"
  verify_peer_mounts "$ns" stock
  check_global_netbird
  ip -n "$ns" link show wt0 >/dev/null 2>&1 && exit 1
  ip netns exec "$ns" python3 "$fixture/snapshot.py" > "$fixture/$ns/rolledback"
  cmp "$fixture/$ns/before" "$fixture/$ns/rolledback"
  echo "WRAPPER_STOCK_ROLLBACK_PASS $ns"
done
ip netns exec "$mgmt" python3 "$fixture/api.py" "$fixture" peers | python3 -c 'import json,sys; p=json.load(sys.stdin); assert len(p)==0; print("WRAPPER_PEERS_AFTER_ROLLBACK",len(p))'
test "$(stat -c '%u:%a:%h' "$fixture/artifacts/netbird")" = 0:700:1
printf '%s  %s\n' c483da5d65193d3eb4576907348fc9cf8f71751be4e1225e2bf886005c5a199e "$fixture/artifacts/netbird" | sha256sum -c >/dev/null
echo ACTUAL_ARTIFACT_UNCHANGED_AFTER_ROLLBACK_PASS
echo ACTUAL_WRAPPER_ACTIVATION_ROLLBACK_NO_ENROLLMENT_PASS
exit 0
'''
(output / "wrapper-proof.sh").write_text(src)
