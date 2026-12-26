# Báo cáo xử lý sự cố — Elasticsearch và Kibana

**Module 05 / Session 17 / Exercise 01 — thực thi ngày 26/12/2026.**

## 1. Kết luận

Kibana không giao tiếp được với Elasticsearch qua transport port **9300** vì Kibana cần **HTTP REST API**, trong môi trường này lắng nghe tại **9200**. DNS không sai. Sửa duy nhất URL kết nối `http://elasticsearch:9300` thành `http://elasticsearch:9200`, sau đó **recreate riêng Kibana**, đã khôi phục readiness và giao diện trình duyệt.

Kết quả được chứng minh bằng HTTP 503 trước sửa, lỗi thật từ Kibana, HTTP 200/green sau sửa, Home UI và truy vấn Dev Tools trả document thật. Không dựng trang lỗi hoặc giả lập response.

## 2. Phạm vi EFK/ELK

Elasticsearch index, lưu và tìm kiếm; Fluentd thu thập/chuyển tiếp log trong EFK; Logstash parse/filter/forward trong ELK; Kibana khám phá và trực quan hóa. **Bài thực hành chỉ triển khai Elasticsearch + Kibana**, chưa phải pipeline ingestion ba thành phần. Không cài Fluentd, Logstash, Filebeat. Log tổng hợp được gửi trực tiếp qua Elasticsearch HTTP API.

## 3. Cấu hình đề gốc

Giữ nguyên tại [`legacy/docker-compose.yml`](legacy/docker-compose.yml):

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

Compose mở rộng để cô lập tài nguyên, lưu data volume, readiness và loopback binding. `docker compose config -q` thành công ngay cả khi cổng upstream sai: validator chỉ kiểm tra mô hình Compose, không hiểu REST/transport protocol của ứng dụng.

## 4. Lỗi tương thích phát hiện trước bài toán kết nối

Lượt đầu Elasticsearch 7.17.0 thoát **1**, `OOMKilled=false`, Kibana còn `created`. JDK đi kèm là Temurin **17.0.1+12**, gặp:

```text
java.lang.NullPointerException: Cannot invoke "jdk.internal.platform.CgroupInfo.getMountPoint()" because "anyController" is null
at jdk.internal.platform.cgroupv2.CgroupV2Subsystem.getInstance(CgroupV2Subsystem.java:81)
```

Rootless daemon chỉ có cgroup controller `pids`; đây là lỗi JDK đọc cgroup, **không phải lỗi cổng Kibana hoặc vm.max_map_count**. Đã kiểm tra launcher image và chạy diagnostic container `--network none`. Thêm `JDK_JAVA_OPTIONS: "-XX:-UseContainerSupport"` **riêng container Elasticsearch**, giữ heap tường minh 512 MiB. Đây là tùy chọn JVM có tài liệu, không thay đổi kernel/cgroup/daemon, không vô hiệu hóa bootstrap checks. Xem [research notes](research-notes.md).

Sau thay đổi tương thích, Elasticsearch trở thành healthy, Kibana mới bắt đầu chạy **vẫn dùng 9300**. Giữ nguyên tùy chọn JVM từ lúc tái hiện lỗi cổng đến sau sửa để tránh lẫn nguyên nhân. Không đổi hai image 7.17.0, không thay JDK/image bằng bản khác. Snapshot Compose lỗi thực tế sau xử lý tương thích: [`evidence/faulty-active-compose.yml`](evidence/faulty-active-compose.yml).

## 5. Ba cổng / hai giao thức

| Cổng | Thành phần | Chức năng |
|---|---|---|
| 9200 | Elasticsearch | HTTP REST API cho Kibana/client |
| 9300 | Elasticsearch | Transport protocol cho node/cluster, không phải REST HTTP |
| 5601 | Kibana | HTTP UI và API Kibana |

Tài liệu Elasticsearch nêu dải HTTP mặc định `9200–9300`, transport `9300–9400`; trong image/lab hiện tại, listener thực tế là HTTP 9200 và transport 9300. Có TCP listener không có nghĩa endpoint hiểu HTTP.

Hai service cùng `rikkei-ss17-bai01_elastic-network`; Docker internal DNS ánh xạ `elasticsearch → 172.21.0.2` tại lần đo. IP này là **bằng chứng**, không hardcode trong cấu hình. URL dùng service name bền vững khi IP đổi.

## 6. Điều tra lỗi cổng 9300

Trước sửa, các điều kiện được kiểm tra độc lập:

1. Elasticsearch API `GET /` trên 9200 trả **200**, phiên bản **7.17.0**, cluster `docker-cluster`.
2. `_cluster/health`: **green**, 1 node, 0 unassigned shards.
3. Từ chính Kibana, Node.js DNS lookup thành công; HTTP 9200 trả JSON/version chính xác.
4. Runtime env của Kibana: `ELASTICSEARCH_HOSTS=http://elasticsearch:9300` (lưu trong identities-before.json).
5. HTTP client từ Kibana đến 9300 trả `Parse Error: Expected HTTP/`.
6. Log Kibana lúc **11:56:48 UTC**:

```text
Unable to retrieve version information from Elasticsearch nodes. Parse Error: Expected HTTP/
```

7. `GET http://127.0.0.1:5601/api/status` lúc **11:58:07 UTC** trả **HTTP/1.1 503 Service Unavailable**, body `Kibana server is not ready yet`; trình duyệt hiển thị chính nội dung đó.

```text
DNS đúng → kết nối port 9300 sai protocol → không có Elasticsearch REST API
        → không đọc được version / chưa migrations → Kibana chưa ready
```

Khác SS15: bài Grafana–Prometheus liên quan upstream IP sai/cũ; bài này **service name đúng nhưng protocol port sai**.

## 7. Sửa và recreate

```diff
-      ELASTICSEARCH_HOSTS: "http://elasticsearch:9300"
+      ELASTICSEARCH_HOSTS: "http://elasticsearch:9200"
```

```bash
bash scripts/docker-lab.sh compose -p rikkei-ss17-bai01 config -q
bash scripts/docker-lab.sh compose -p rikkei-ss17-bai01 up -d --no-deps --force-recreate kibana
```

`restart kibana` chỉ dừng/chạy lại container cũ, không cập nhật env từ YAML. `up --force-recreate` tạo container mới với env mới. `--no-deps` không recreate Elasticsearch.

| Tài nguyên | Trước sửa | Sau sửa |
|---|---|---|
| Elasticsearch ID | `f76c7ebeee6f188bdac8e7799dd3ccf41e60fee6a91c650ec9430cb80e54a6d0` | Giữ nguyên |
| Kibana ID | `cce494487cee466f2d0cfed95a9ae6f850ce16f29e53df9ddc0321ae63f88da9` | `704a1c7a97116c17e9efbedd65179302aadccd2fe56445555e80f110a899b445` |
| ES volume | `rikkei-ss17-bai01_elasticsearch-data` | Giữ nguyên cả mount |
| Kibana env | `http://elasticsearch:9300` | `http://elasticsearch:9200` |

## 8. Phục hồi và browser

- 12:01:00 UTC: `.kibana` và `.kibana_task_manager` migrations hoàn tất, mỗi nhánh ghi **1077 ms**.
- 12:01:13 UTC: `Kibana is now available (was degraded)`.
- `/api/status` thực tế của **7.17.0** dùng `.status.overall.state = "green"` (không áp đặt schema bản mới). `core:elasticsearch@7.17.0`: `Elasticsearch is available`, state green.
- Trình duyệt headed Chrome trên workspace Hyprland **27** truy cập Home tại `http://127.0.0.1:5601/app/home#/`, bấm “Explore on my own”, mở Dev Tools từ UI.
- Query Dev Tools `GET rikkei-ss17-bai01-demo-logs/_search` trả **200 OK**, `hits.total.value=1`, document `connectivity-proof`.
- Có một thao tác nhập Ace editor ban đầu nối nhầm vào query mẫu và trả 405; đã chọn toàn bộ editor, nhập lại query đúng rồi nhận 200. Response 405 đó không phải lỗi kết nối còn tồn tại; bản ghi giữ nguyên trong evidence.
- Không tạo Index Pattern/Discover (phần tùy chọn), không tuyên bố đã kiểm thử.

## 9. Dữ liệu tổng hợp / cảnh báo

Index demo 1 primary, **0 replicas**, count=1. Timestamp sinh thực tế **2026-12-26T12:01:49.950773Z**. Không dùng log ứng dụng thật. Script `VERIFY_DEMO=1 bash scripts/verify-stack.sh` kiểm tra DNS, HTTP nội bộ, trạng thái service, env, health, readiness, document count và truy vấn qua Kibana Console proxy; exit 0.

Cảnh báo encryption key/session cookies/alerting APIs và deprecation là cảnh báo lab có thật, không xóa log để tạo “sạch”. Chúng không ngăn Home/Console và readiness. Security Elasticsearch bị tắt **chỉ trong lab này**; không publish 9200/9300, Kibana chỉ loopback. Rootless cgroup không đo/giới hạn RAM đầy đủ: báo cáo RSS và hạn chế riêng.

## 10. Bằng chứng và trạng thái tái sử dụng

12 ảnh thật chụp Kitty hoặc browser với `grim`, không chụp agent/token/unrelated apps. Ảnh terminal trình bày **bản ghi thực thi đã lưu**, ghi rõ source, không giả vờ lệnh được chạy lại ở thời điểm chụp. SHA-256 tại [`evidence/SHA256SUMS`](evidence/SHA256SUMS).

Sau kiểm chứng, dừng riêng project bằng `compose stop`; giữ image, network, volume và demo. Lệnh resume ở README. Không dùng `down -v`, prune, đổi sysctl hoặc hạ tầng khác.
