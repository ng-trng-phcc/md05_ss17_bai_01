# M05 · SS17 · Bài 01 — Elasticsearch & Kibana

**Kết luận:** Kibana cần Elasticsearch **HTTP API trên cổng 9200**, không phải **transport port 9300**. Service name `elasticsearch` đúng vẫn không bù được port/protocol sai. Đã tái hiện lỗi thật, sửa **9300 → 9200**, recreate riêng Kibana, xác nhận readiness, Home UI và truy vấn Dev Tools thành công.

> Lab cục bộ dùng hai image chính thức **7.17.0** đúng đề, trên openSUSE Tumbleweed/amd64. Đây là phiên bản lịch sử, **không production-ready**. Stack hiện **đã dừng để tiết kiệm RAM**, image và dữ liệu vẫn giữ nguyên.

## 1. Mục tiêu và kiến trúc EFK/ELK

| Thành phần | Vai trò |
|---|---|
| Elasticsearch | Index, lưu trữ và tìm kiếm log/sự kiện |
| Fluentd (EFK) | Thu thập, định tuyến và chuyển tiếp log |
| Logstash (ELK) | Thu thập, parse/filter/biến đổi và chuyển tiếp sự kiện |
| Kibana | UI khám phá, truy vấn và trực quan hóa dữ liệu |

**Phạm vi thực tế: chỉ Elasticsearch + Kibana**, là nền tảng cho EFK/ELK tương lai, chưa có pipeline ingestion ba thành phần. Không cài collector; chỉ nạp một document tổng hợp không nhạy cảm.

```text
Browser — http://127.0.0.1:5601
   |
   | Port 5601 (host loopback → container 5601)
   v
Kibana 7.17.0
   |
   | HTTP — Port 9200 — http://elasticsearch:9200
   | Docker DNS trên bridge riêng
   v
Elasticsearch 7.17.0
   |
   v
Volume: rikkei-ss17-bai01_elasticsearch-data
```

## 2. Cấu hình lỗi gốc và nguyên nhân

Giữ nguyên đề ở [`docs/legacy/docker-compose.yml`](docs/legacy/docker-compose.yml):

```yaml
services:
  elasticsearch:
    image: docker.elastic.co/elasticsearch/elasticsearch:7.17.0
    environment:
      - discovery.type=single-node

  kibana:
    image: docker.elastic.co/kibana/kibana:7.17.0
    environment:
      - ELASTICSEARCH_HOSTS=http://elasticsearch:9300
```

| Port thực tế | Chức năng | Kibana sử dụng? |
|---|---|---|
| **9200** | Elasticsearch HTTP REST API | **Có**, HTTP/HTTPS |
| **9300** | Elasticsearch transport giữa các node/cluster | **Không** |
| **5601** | Kibana HTTP UI / API | Browser/client truy cập |

Docker DNS phân giải `elasticsearch → 172.21.0.2` tại lần đo; HTTP nội bộ **9200 trả 200**, nhưng **9300 trả parse error**. Compose YAML hợp lệ không có nghĩa application URL đúng. Không hardcode IP, không đổi host port để “sửa” giao tiếp nội bộ. Khác SS15 (upstream IP sai/cũ), đây là **đúng service name, sai protocol port**.

Log Kibana thật lúc 11:56:48 UTC:

```text
Unable to retrieve version information from Elasticsearch nodes. Parse Error: Expected HTTP/
```

`/api/status` trả **HTTP 503**, body `Kibana server is not ready yet`; trình duyệt cũng hiển thị lỗi thật. Trong khi đó Elasticsearch độc lập vẫn **green**, 1 node, version 7.17.0.

![Cấu hình sai](homework/session_17/exercise_01/01_incorrect_elasticsearch_port.png)
![Kibana chưa ready thật](homework/session_17/exercise_01/04_kibana_not_ready.png)
![Log kết nối thật](homework/session_17/exercise_01/05_kibana_connection_error_logs.png)

## 3. Compose đã sửa — đầy đủ

```yaml
name: rikkei-ss17-bai01
services:
  elasticsearch:
    image: docker.elastic.co/elasticsearch/elasticsearch:7.17.0
    container_name: rikkei-ss17-bai01-elasticsearch
    environment:
      discovery.type: "single-node"
      ES_JAVA_OPTS: "-Xms512m -Xmx512m"
      # Bundled JDK 17.0.1 crashes on this rootless cgroup-v2 host.
      # Documented JVM switch, local lab only; explicit heap remains mandatory.
      JDK_JAVA_OPTIONS: "-XX:-UseContainerSupport"
      xpack.security.enabled: "false"
    volumes:
      - elasticsearch-data:/usr/share/elasticsearch/data
    networks:
      - elastic-network
    healthcheck:
      test:
        - CMD-SHELL
        - curl -fsS --max-time 4 http://localhost:9200/ >/dev/null || exit 1
      interval: 10s
      timeout: 5s
      retries: 12
      start_period: 30s
    logging:
      options:
        max-size: "10m"
        max-file: "2"
  kibana:
    image: docker.elastic.co/kibana/kibana:7.17.0
    container_name: rikkei-ss17-bai01-kibana
    environment:
      SERVER_HOST: "0.0.0.0"
      ELASTICSEARCH_HOSTS: "http://elasticsearch:9200"
      NODE_OPTIONS: "--max-old-space-size=768"
    ports:
      - "127.0.0.1:${KIBANA_HOST_PORT:-5601}:5601"
    depends_on:
      elasticsearch:
        condition: service_healthy
    networks:
      - elastic-network
    logging:
      options:
        max-size: "10m"
        max-file: "2"
networks:
  elastic-network:
    driver: bridge
volumes:
  elasticsearch-data:
```

**Adaptation có bằng chứng:** lần khởi động đầu JDK 17.0.1 trong ES bị NPE `CgroupV2Subsystem... anyController is null` trên rootless cgroup v2, exit 1, không OOM. Dùng tùy chọn JVM có tài liệu `JDK_JAVA_OPTIONS=-XX:-UseContainerSupport` riêng container để giữ đúng image 7.17.0; không đổi kernel/daemon/bootstrap checks. Giữ adaptation này cố định trong cả pha lỗi 9300 và pha sửa 9200. [Phân tích đầy đủ](docs/troubleshooting-report.md#4-lỗi-tương-thích-phát-hiện-trước-bài-toán-kết-nối).

## 4. Recreate, không chỉ restart

```bash
bash scripts/docker-lab.sh compose -p rikkei-ss17-bai01 config -q
bash scripts/docker-lab.sh compose -p rikkei-ss17-bai01 up -d --no-deps --force-recreate kibana
```

`restart` tái dùng env container cũ. `up --force-recreate` áp dụng env YAML mới. Runtime env đã xác nhận `http://elasticsearch:9200`; Kibana đổi ID **cce494487cee → 704a1c7a9711**, Elasticsearch ID **f76c7ebeee6f** và data volume giữ nguyên.

![Cấu hình đã sửa](homework/session_17/exercise_01/06_corrected_elasticsearch_hosts.png)
![Recreate thật](homework/session_17/exercise_01/07_kibana_recreated.png)

## 5. Kết quả kiểm chứng

| Kiểm chứng | Kết quả thật |
|---|---|
| Image/API versions | Elasticsearch **7.17.0**, Kibana **7.17.0**, linux/amd64 từ docker.elastic.co |
| Elasticsearch `/` | HTTP 200, cluster `docker-cluster` |
| Cluster health | **green**, 1 node, sau demo 8 primary/0 unassigned |
| DNS từ Kibana | `elasticsearch` phân giải được |
| Saved-object migrations | `.kibana` và task manager hoàn tất, 1077 ms |
| Kibana readiness | HTTP 200; schema 7.17.0 `.status.overall.state="green"` |
| Kibana Home | Browser headed mở, tương tác được, không còn server-not-ready |
| Demo index | `rikkei-ss17-bai01-demo-logs`, 1 primary/0 replicas, count **1** |
| Truy vấn từ Kibana | Dev Tools **200 OK**, trả document `connectivity-proof` |
| Script | `VERIFY_DEMO=1 bash scripts/verify-stack.sh`: exit 0, Overall PASS |

![ES HTTP thật](homework/session_17/exercise_01/03_elasticsearch_http_api.png)
![Kibana ready](homework/session_17/exercise_01/08_kibana_status_healthy.png)
![Kibana hoạt động](homework/session_17/exercise_01/09_kibana_interface_working.png)
![Query thật qua Kibana](homework/session_17/exercise_01/10_elasticsearch_query_from_kibana.png)
![Verification thật](homework/session_17/exercise_01/12_elastic_stack_verification.png)

Document tổng hợp có timestamp UTC sinh động **2026-12-26T12:01:49.950773Z**, message `Elasticsearch and Kibana connectivity verified`. Không tạo Index Pattern/Discover (tùy chọn), không dùng log ứng dụng thật. Cảnh báo encryption keys/deprecations của lab vẫn được giữ, không nhầm với lỗi kết nối đang chặn readiness.

## 6. Tài nguyên và giới hạn

- Máy vật lý 15,26 GiB RAM, Docker rootless **29.9.2-ce**, Compose **5.8.0**; không dùng monitoring/CI VM.
- RAM khả dụng ngay trước startup **~4,63 GiB**; disk trống ~328 GiB; `vm.max_map_count=1048576` đủ, **không chỉnh sysctl**.
- ES heap **512 MiB**; sau ready RSS tiến trình ES **1014,89 MiB**, Kibana **512,23 MiB**, tổng **1527,12 MiB** tại sample 12:02 UTC. Đây không phải footprint cố định.
- Daemon thiếu memory controller: `docker stats` báo `0B / 0B`, **không phải RAM thật**; dùng process RSS và MemAvailable để bổ sung. RSS không bằng container working set, không tính đầy đủ page cache.
- Host lúc ready còn ~5,51 GiB RAM khả dụng; swap dùng ~4 GiB trong phiên nhiều agent là hạn chế cần theo dõi, không tùy tiện quy kết cho stack hoặc tắt swap.
- Sample idle muộn CPU ES/Kibana **0,18% / 0,83%**. Không OOM. Chỉ dừng project SS17, giữ nguyên workload khác.
- Sau stop, toàn bộ PID SS17 đã thoát; MemAvailable tăng **6.602.928.128 → 8.272.138.240 byte** (~1,55 GiB). Số chênh host còn chịu ảnh hưởng workload đồng thời.

![Tài nguyên thực tế](homework/session_17/exercise_01/11_elastic_stack_resource_usage.png)

## 7. Chạy lại / tái hiện

```bash
cd /home/white_ember/DevOps-Lab/md05_ss17_bai_01

# Endpoint hiện hữu, chỉ áp dụng shell này; không đổi Docker context/global config.
export DOCKER_HOST=unix:///run/user/1000/docker.sock

# Luôn kiểm tra lại RAM, port và kernel trước mỗi lượt chạy.
free -h
ss -ltnp
/usr/sbin/sysctl vm.max_map_count
docker compose -p rikkei-ss17-bai01 config -q
docker compose -p rikkei-ss17-bai01 up -d
python3 scripts/wait-kibana.py
VERIFY_DEMO=1 bash scripts/verify-stack.sh

# Browser: http://127.0.0.1:5601
# Dev Tools: GET rikkei-ss17-bai01-demo-logs/_search

# Giữ volume/image/demo, trả tài nguyên runtime.
docker compose -p rikkei-ss17-bai01 stop
```

`scripts/docker-lab.sh` tự chọn rootless socket hiện hữu nếu socket mặc định không có; có thể dùng thay `docker` để tránh export. Nếu host 5601 bận, đặt `KIBANA_HOST_PORT=15601` trong `.env` từ mẫu `.env.example`; browser dùng 15601, **container vẫn 5601**. Không dừng service khác để giành port.

**Tái hiện lỗi có kiểm soát (tùy chọn, gây gián đoạn Kibana của bài này):**

```bash
bash scripts/reproduce-port-failure.sh --confirm-local-lab
```

Script chỉ dùng project cố định sau kiểm tra labels/network/version/readiness, override tạm port 9300, đợi lỗi thật +503 và trap restore port 9200/recreate/verify. YAML chính luôn giữ corrected. Script này được kiểm tra cú pháp; **không chạy regression lần hai trong phiên nộp bài**, vì bằng chứng lỗi gốc đã có.

Fresh clone chưa có demo: sau startup có thể chạy `python3 scripts/seed-demo.py` **một lần** rồi verify. Script không xóa/ghi đè index đã có; nếu index tồn tại, chủ ý dừng với lỗi thay vì hủy dữ liệu. Helpers `start-faulty-stack.sh`, `correct-port.py`, `recreate-kibana.py` mô tả các bước đã thực thi ban đầu, không phải lệnh resume thông thường.

## 8. An toàn và bằng chứng

- Không publish Elasticsearch 9200/9300; Kibana chỉ loopback 127.0.0.1.
- Tắt ES security chỉ cho **lab cục bộ riêng**, không sửa deployment khác. Production cần phiên bản được hỗ trợ, authentication, authorization, TLS và network restrictions.
- Không privileged, không mount Docker socket, không đổi UFW, global Git/Docker, SSH agent, VM, PostgreSQL, Grafana/Prometheus hoặc Nginx.
- 12 PNG thật tại [`homework/session_17/exercise_01/`](homework/session_17/exercise_01/). Terminal screenshots hiển thị **bản ghi output thực đã lưu**, browser screenshots là giao diện live. Không dựng ảnh hoặc response giả. [SHA-256](docs/evidence/SHA256SUMS).
- Stack đã dừng; volume, network, hai image và synthetic data vẫn tồn tại. [Bằng chứng final state](docs/evidence/final-state.txt).

## 9. Hồ sơ nộp bài

- [Nghiên cứu tài liệu chính thức](docs/research-notes.md)
- [Báo cáo troubleshooting](docs/troubleshooting-report.md)
- [Bảng kiểm chứng](docs/verification-results.md)
- [Đánh giá tài nguyên](docs/resource-assessment.md)
- [Lệnh đã thực thi](homework/session_17/exercise_01/linux_commands.txt)
- [Raw logs và HTTP/API evidence](docs/evidence/)
- [Repository](https://github.com/ng-trng-phcc/md05_ss17_bai_01)
- [Release `ss17-bai-01`](https://github.com/ng-trng-phcc/md05_ss17_bai_01/releases/tag/ss17-bai-01) — 12 PNG + command ledger + Compose + 4 reports = **18 assets**.

Commit cuối theo đề: `26-12-26 | md05_ss17_bài_01`; identity chỉ cấu hình **repository-local**.
