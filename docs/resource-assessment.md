# Đánh giá tài nguyên — SS17 Bài 01

## Cổng kiểm soát trước khởi động

- Máy vật lý openSUSE Tumbleweed 20261120, Linux `7.3.5-1-default`, x86_64, 12 CPU logic; RAM tổng 15,26 GiB.
- Docker rootless hiện hữu: `unix:///run/user/1000/docker.sock`, Engine `29.9.2-ce`, Compose `5.8.0`. Socket rootful mặc định không tồn tại. Không khởi động daemon mới, không đổi Docker context dùng chung.
- Lần đo ban đầu: MemAvailable **6.110.687.232 byte (~5,69 GiB)**; swap tổng 16 GiB, đang dùng ~21,5 MiB; đĩa trống ~328 GiB; load average 1,52 / 1,35 / 1,49. Memory PSI avg10/60/300 đều 0.
- `vm.max_map_count=1048576`, lớn hơn mốc 262144 của tài liệu 7.17; **không chỉnh sysctl**.
- VM `rikkei-staging` đang tắt; không thấy VM CI runner trong danh sách system libvirt. Không sử dụng VM.
- SS11, SS15 và MSSQL đang có container; PostgreSQL/MySQL cùng ứng dụng host vẫn hoạt động. Không dừng hoặc sửa tài nguyên của chúng.
- Cổng host 5601/9200/9300 chưa có listener ở lần kiểm tra. Chỉ dự kiến publish `127.0.0.1:5601:5601`; không publish Elasticsearch.

## Quyết định

Cho phép một lượt chạy lab có giám sát: dự trù khoảng 2–3 GiB cho hai dịch vụ và giữ ít nhất ~2 GiB RAM khả dụng cho host/tác vụ đồng thời. Kiểm tra lại RAM ngay trước startup. Dừng riêng stack này nếu MemAvailable xuống dưới 1,5 GiB hoặc có áp lực bộ nhớ đáng kể.

- Elasticsearch: `-Xms512m -Xmx512m`; heap không phải tổng RAM, còn off-heap, thread stacks, mmap và file cache.
- Kibana: `NODE_OPTIONS=--max-old-space-size=768`; đây chỉ là trần V8 old-space cho lab, **không phải container memory limit**.
- Daemon rootless báo **No memory limit support / No swap limit support / No cpu cfs quota support**. Không cấu hình `mem_limit` giả tạo, không thay đổi cgroup/daemon host. `docker stats` trả `0B / 0B` cho container hiện hữu: không thể dùng giá trị này làm số đo RAM thật.
- Bổ sung đo RSS tiến trình trên host/container và RAM host. RSS là proxy, không bao gồm đầy đủ page cache và không tương đương cgroup working set; ghi rõ hạn chế.
- Không tắt swap, không thêm collectors, không mua dịch vụ, không mount Docker socket vào stack.

## Số đo runtime

- Preflight lưu file lúc 11:51 UTC: MemAvailable **5.796.306.944 byte (~5,40 GiB)**; ngay trước startup 11:52 UTC: **4.856.172 KiB (~4,63 GiB)**, vượt gate 4 GiB. Các tác vụ đồng thời làm số đo thay đổi; không dùng dung lượng RAM vật lý thay RAM khả dụng.
- Sau ready lúc **12:02:00 UTC** ([raw](evidence/11-resources-ready.txt)):

| Chỉ số | Số đo thực |
|---|---|
| ES process RSS (tổng tini/java/controller) | **1.039.248 KiB = 1014,89 MiB** |
| Kibana process RSS (tini/node) | **524.524 KiB = 512,23 MiB** |
| Tổng process RSS hai container | **1.563.772 KiB = 1527,12 MiB** |
| MemAvailable host | **5.917.835.264 byte ≈5,51 GiB** |
| Docker CPU ES / Kibana tại sample | **11,82% / 1,00%** (gần khởi động) |
| Docker memory | `0B / 0B` — không có accounting, **không phải footprint thật** |
| Host swap đang dùng | ~4,06 GiB trên 16 GiB |
| PSI memory avg10 / avg60 | 0,00 / 0,00 tại sample ready |
| OOMKilled | false cho cả hai |

- Sample muộn **12:05:03 UTC**: ES RSS 1.072.840 KiB (~1047,70 MiB), Kibana 552.152 KiB (~539,21 MiB), tổng ~1586,91 MiB; Docker CPU **0,18% / 0,83%**, MemAvailable ~5,0 GiB. Không có footprint cố định chung cho mọi máy.
- Swap tăng từ ~64 MiB preflight lên ~4 GiB trong phiên nhiều agent có image extraction, VS Code và browser. Không đủ dữ liệu quy kết toàn bộ cho stack; đây là **hạn chế tài nguyên đáng lưu ý**, không che giấu. Không tắt swap hoặc can thiệp tác vụ khác. MemAvailable vẫn trên gate dừng, không có OOM; dừng stack ngay sau thu bằng chứng để trả RAM.
- Lỗi startup ban đầu do JDK/cgroup, không do OOM. Dùng JVM switch có tài liệu `JDK_JAVA_OPTIONS=-XX:-UseContainerSupport` riêng container; không thêm giả container memory limits, không đổi global cgroup. Heap vẫn tường minh 512 MiB.
- `ps %CPU` trong Docker top là trung bình lifetime; không đánh đồng với sample hiện thời trong `docker stats`. RSS có thể đếm shared pages và không gồm toàn bộ cache, nên chỉ là process-memory proxy, không phải phép đo chính xác working set container.

## Bảo toàn workload đồng thời

Baseline IDs/names lưu trong `evidence/baseline-containers.json`. Chỉ các lệnh mutating Compose của project `rikkei-ss17-bai01` được chạy. Không mount Docker socket, không attach mạng SS11/SS15/MSSQL, không thay PostgreSQL/VM/UFW/Nginx hay shared auth. So sánh sau dừng trong `evidence/final-state.txt`; mọi thay đổi vòng đời riêng của agent khác không được quy kết là thao tác của bài này.

## Sau dừng (12:10:15 UTC)

- `compose stop` chỉ SS17: Kibana exit 0; Elasticsearch exit 143 khi nhận SIGTERM, **không OOM**. Không coi exit 143 do stop là crash khởi động.
- PID `[43457, 43486, 43810, 48608, 48651]` đều không còn trong `/proc`; xác nhận RSS tiến trình SS17 được giải phóng.
- MemAvailable tăng **6.602.928.128 → 8.272.138.240 byte**, khoảng **1,55 GiB**; có thể bị tác động đồng thời nên không coi là footprint chính xác.
- Volume và digest hai image giữ nguyên; network ID `6829a0790fdeaea453ce33d15220d1e0298a9db47bda21b06a5617c1157b5f0b` còn tồn tại.
- Grafana/Prometheus/MSSQL baseline IDs còn và running, OOMKilled=false. SS11 bài 01 baseline IDs không còn; agent đồng thời đã có project `rikkei-ss11-bai02` đang chạy. Không khẳng định SS11 bất biến, chỉ khẳng định bài này không tác động tài nguyên đó. PostgreSQL và MySQL host vẫn có listener.
