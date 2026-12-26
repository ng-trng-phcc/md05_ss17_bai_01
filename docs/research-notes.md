# Nghiên cứu tài liệu chính thức

Ngày truy cập: **26/12/2026**. Tài liệu nhánh 7.17 hiện minh họa patch 7.17.29; bài này ghim **7.17.0** đúng đề, không tự nâng cấp. Nhánh 7.17 và đặc biệt 7.17.0 là phần mềm lịch sử; không đề xuất cho triển khai production mới.

| Nguồn chính thức đã đọc | Kết luận áp dụng |
|---|---|
| [Elasticsearch Docker 7.17](https://www.elastic.co/guide/en/elasticsearch/reference/7.17/docker.html) | Image từ registry `docker.elastic.co`; cấu hình qua environment; volume tại `/usr/share/elasticsearch/data`; ví dụ lab heap 512 MiB; Linux `vm.max_map_count` tối thiểu 262144 cho production. |
| [Networking 7.17](https://www.elastic.co/guide/en/elasticsearch/reference/7.17/modules-network.html) | REST dùng HTTP interface; node/remote cluster dùng transport interface. `http.port` mặc định là **range 9200–9300**, transport là **9300–9400**; thực tế thường chọn 9200 và 9300 khi trống. Không nhầm range cấu hình với việc cùng một listener phục vụ cả hai protocol. |
| [Bootstrap checks 7.17](https://www.elastic.co/guide/en/elasticsearch/reference/7.17/bootstrap-checks.html) | Production failure có thể ngăn khởi động; single-node tự bầu master và không join node khác. Không thêm workaround để né diagnostic. |
| [JVM options 7.17](https://www.elastic.co/guide/en/elasticsearch/reference/7.17/jvm-options.html) → [Advanced configuration](https://www.elastic.co/guide/en/elasticsearch/reference/7.17/advanced-configuration.html) | Xms=Xmx; heap thường không quá 50% RAM khả dụng cho node; còn off-heap, JVM và filesystem cache. ES_JAVA_OPTS phù hợp test, production ưu tiên file `jvm.options.d`. |
| [Kibana Docker 7.17](https://www.elastic.co/guide/en/kibana/7.17/docker.html) | `ELASTICSEARCH_HOSTS` chuyển thành `elasticsearch.hosts`; ví dụ dùng `http://es01-test:9200`; Docker mặc định server.host=0.0.0.0; UI localhost:5601. |
| [Kibana settings 7.17](https://www.elastic.co/guide/en/kibana/7.17/settings.html) | `elasticsearch.hosts` là URL HTTP/HTTPS; server.port mặc định 5601; Console bật mặc định; saved-object migrations cần Elasticsearch. Không coi container Running là Ready. |
| [Cluster health API 7.17](https://www.elastic.co/guide/en/elasticsearch/reference/7.17/cluster-health.html) | green: đủ primary/replica; yellow: primary có, replica chưa đủ; red: thiếu primary. Yellow single-node không đồng nghĩa HTTP không hoạt động. |
| [Compose networking](https://docs.docker.com/compose/how-tos/networking/) | Service cùng project network phân giải nhau bằng service name; IP có thể đổi khi recreate; giao tiếp nội bộ dùng container port, không dùng host published port. |
| [Compose services](https://docs.docker.com/reference/compose-file/services/) | Service gồm image và runtime config; container_name riêng; xem thêm container/workload spec cho environment, ports, healthcheck, depends_on. YAML hợp lệ không bảo đảm ứng dụng dùng đúng protocol port. |

## Quyết định cấu hình

- Chỉ Elasticsearch và Kibana cùng bản 7.17.0; không triển khai collector. Đây là nền tảng ES–Kibana cho EFK/ELK tương lai.
- Giữ nguyên đề ở `docs/legacy/docker-compose.yml`; cấu hình đang chạy ban đầu **9300**, chỉ sửa sau khi có lỗi thật.
- Single-node, heap ES 512 MiB; V8 old-space Kibana 768 MiB để hạn chế áp lực lab; không coi các heap là tổng RAM.
- Không publish 9200/9300. Chỉ `127.0.0.1:5601:5601`. Tắt ES security **riêng lab**. Production cần authn/authz, TLS, hạn chế mạng và phiên bản được hỗ trợ.
- Tên project `rikkei-ss17-bai01`, network `rikkei-ss17-bai01_elastic-network`, volume `rikkei-ss17-bai01_elasticsearch-data`.
- Rootless daemon không có memory controller; không cấu hình giới hạn container không thực thi được. Theo dõi RSS và MemAvailable; không sửa host.
- Restart tái dùng container/env cũ; `up -d --no-deps --force-recreate kibana` áp dụng environment mới mà không recreate Elasticsearch.

## Phân biệt EFK / ELK

- Elasticsearch: index, lưu trữ và tìm kiếm.
- Fluentd (EFK): thu thập, định tuyến, chuyển tiếp log.
- Logstash (ELK): input/filter/output, parse và biến đổi sự kiện.
- Kibana: UI khám phá, truy vấn, trực quan hóa dữ liệu Elasticsearch.
- Document demo được gửi trực tiếp qua HTTP; không chứng minh một pipeline ingestion ba thành phần đã vận hành.

## Runtime findings

- Hai image chính thức đã pull thành công, **linux/amd64**, phiên bản API cả hai **7.17.0**.
- Elasticsearch digest: `sha256:577b382dda5d05385aea8c7b60dad97e02ff41ca0da54f723151c2aed9ac8f54`.
- Kibana digest: `sha256:2673a3599185f4ebf363077580064daa817903ccf9fda3ccf6f4fc0abdf0a6eb`.
- Image sizes do Docker inspect báo: ES 1.003.939.463 byte; Kibana 1.428.970.290 byte. Đây không phải archive đưa vào repository.
- Image ES có `/usr/bin/curl` 7.68.0; nofile soft/hard 524288, đủ cho healthcheck/khởi động.
- Bundled Temurin JDK **17.0.1+12** gặp NPE `CgroupV2Subsystem.getInstance` trên host rootless cgroup v2 chỉ có controller pids. Không phải bootstrap/kernel-limit failure, OOMKilled=false.
- Đã đọc [Oracle Java 17 launcher reference](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html): `JDK_JAVA_OPTIONS` prepend tùy chọn tới mỗi JVM launcher; **`-XX:-UseContainerSupport`** tắt autodetect tài nguyên container. Dùng riêng ES lab, giữ Xms=Xmx512m; không sửa host hoặc bỏ bootstrap checks. Cờ cần áp dụng cả JVM launcher/parser, vì chỉ ES_JAVA_OPTS được parse quá muộn đối với NPE trong launcher. Diagnostic `bin/elasticsearch --version` và API hoạt động sau đó xác nhận giải pháp. Tùy chọn này không biến rootless daemon thành có cgroup accounting/limits; không dùng làm khuyến nghị production.
- [Elastic support matrix](https://www.elastic.co/support/matrix) được tra qua tìm kiếm chính thức: có cảnh báo Elasticsearch 7.15.1–7.17.6 với bundled JDK trên cgroup v2. Không tự nâng image để né đề; nếu không áp dụng adaptation lab này được, cần báo blocker và đề xuất cặp matched-version đã được xác minh, không đổi major âm thầm.
- Lỗi Kibana thực tế ở 9300 là **Parse Error: Expected HTTP/**, không phải DNS failure. Sau correction 9200, API 7.17.0 trả overall **state=green** (schema legacy), Elasticsearch available; migrations hoàn tất.
- Các raw evidence tại [`evidence/`](evidence/), được thu từ thực thi chứ không suy ra từ tag.
