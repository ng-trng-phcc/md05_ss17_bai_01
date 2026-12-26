# Kết quả kiểm chứng thực tế

Ngày 26/12/2026; API/container measurements trước khi dừng stack. Sau khi dừng, readiness đương nhiên không còn phục vụ; xem final-state evidence thay vì diễn giải là regression.

| Verification | Expected | Actual | Status |
|---|---|---|---|
| Docker Compose configuration | Valid | `config -q` exit 0 cả trước/sau sửa | PASS |
| Elasticsearch container | Running | `f76c7ebeee6f`, healthy, OOMKilled=false | PASS |
| Elasticsearch HTTP API | Reachable | 9200 HTTP 200, version 7.17.0, docker-cluster | PASS |
| Elasticsearch service DNS | Resolved | Lookup từ Kibana: 172.21.0.2 | PASS |
| Elasticsearch cluster health | green/yellow, non-red | green, 1 node; sau demo 8 active primary, 0 unassigned | PASS |
| Kibana with port 9300 | Unready | /api/status HTTP 503, server is not ready yet | PASS |
| Actual Kibana error logs | Connection error | `Unable to retrieve version information from Elasticsearch nodes. Parse Error: Expected HTTP/` | PASS |
| Corrected port | 9200 | YAML + runtime `http://elasticsearch:9200` | PASS |
| Kibana container recreation | Successful | cce494487cee → 704a1c7a9711 | PASS |
| Elasticsearch preservation | Same ID and volume | f76c7ebeee6f không đổi; mount/volume không đổi | PASS |
| Kibana readiness | Ready | HTTP 200, version 7.17.0, `.status.overall.state=green`; ES available | PASS |
| Kibana browser access | Working | Headed Chrome Home, tương tác Explore và Dev Tools thành công | PASS |
| Synthetic document | Indexed/retrievable | index acknowledged, created, found=true, count=1 | PASS |
| Elasticsearch query from Kibana | Successful | Dev Tools 200 OK, hits.total.value=1 | PASS |
| Automated checks | exit 0 | `VERIFY_DEMO=1 bash scripts/verify-stack.sh`, Overall PASS | PASS |
| Loopback boundary | No public exposure | Kibana 127.0.0.1:5601; ES không có host PortBindings | PASS |
| Matching official images | 7.17.0 linux/amd64 | Registry docker.elastic.co; API xác nhận cả hai 7.17.0 | PASS |
| Memory measurement | Truthful observation | Docker 0B do thiếu controller; RSS fallback, không gọi 0B là usage | PASS with limitation |
| Index Patterns / Discover | Optional | Không tạo/không kiểm thử | SKIP |

## Các lỗi trung gian được giữ nguyên

- Elasticsearch startup đầu tiên exit 1 do bundled JDK/cgroup v2; đã xử lý trong phạm vi container, **không** gắn nhãn thành lỗi Kibana 9300.
- Readiness helper lượt đầu chưa bắt RemoteDisconnected trong lúc boot; sửa exception handling và chạy lại, API thực tế green. Không dùng exception đó để khẳng định server ready.
- Thao tác nhập query Dev Tools đầu tiên tạo query sai → 405; truy vấn đúng sau đó → 200. Đây là lỗi thao tác UI, không che giấu.
- Screenshot helper có lần phát hiện focus bị lấy bởi tác vụ đồng thời và abort không chụp; ảnh không đúng nội dung ban đầu được thay bằng ảnh chụp thật đã kiểm tra. Không chỉnh nội dung ảnh.
- Browser Chrome for Testing hiện có cảnh báo phiên bản cũ; chỉ dùng kiểm thử loopback, không đăng nhập tài khoản trong phiên này, không cập nhật browser chung.

## Bằng chứng gốc

- [Preflight](evidence/preflight.txt), [image/runtime compatibility](evidence/faulty-startup.txt)
- [Elasticsearch HTTP](evidence/03-elasticsearch-http.txt), [health sau demo](evidence/cluster-health-after.txt)
- [Kibana lỗi](evidence/05-kibana-fault-logs.txt), [503](evidence/04-kibana-http-failure.txt), [DNS/HTTP 9200 vs 9300](evidence/dns-and-http.txt)
- [IDs trước](evidence/identities-before.json), [IDs sau](evidence/identities-after.json), [recreation](evidence/07-recreation.txt)
- [Readiness API JSON](evidence/kibana-status.json), [logs recovery](evidence/kibana-recovery-logs.txt)
- [Demo index](evidence/seed-demo.txt), [Dev Tools output](evidence/10-browser-query-success.txt)
- [Automated verification](evidence/12-verification.txt), [resource measurements](evidence/11-resources-ready.txt)
- [Screenshot manifest / SHA-256](evidence/SHA256SUMS)
- GitHub publication / tag / per-asset remote checks: `evidence/github-release-verification.txt`.
