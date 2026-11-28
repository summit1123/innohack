#!/bin/zsh
cd -- "${0:A:h}" || exit 1
# An older server may still be holding a player's in-memory consultation.
for port in 7841 7845 7846 7847; do
  url="http://127.0.0.1:$port"
  if ! headers=$(curl -sSI --max-time 2 "$url/index.html" 2>/dev/null); then
    break
  fi
  if /usr/bin/grep -qi '^X-Jeonse-Game: room-signed-3' <<< "$headers"; then
    open "$url"
    exit 0
  fi
  if [[ "$port" == 7847 ]]; then
    print '게임 서버 포트가 모두 사용 중이에요.'
    exit 1
  fi
done
python3 server.py "$port" &
server_pid=$!
trap 'kill "$server_pid" 2>/dev/null' EXIT
for attempt in {1..40}; do
  kill -0 "$server_pid" 2>/dev/null || exit 1
  if curl -fsS "$url/index.html" >/dev/null 2>&1; then
    open "$url"
    wait "$server_pid"
    exit $?
  fi
  sleep .15
done
print '게임 서버를 열지 못했어요.'
exit 1
