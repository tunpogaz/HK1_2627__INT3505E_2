# Kế hoạch kinh doanh API: TaxCheck VN

Sản phẩm cung cấp REST API xác thực mã số thuế doanh nghiệp Việt Nam theo chuẩn modulo-11 và kiểm tra định dạng hóa đơn điện tử theo Thông tư 78/2021/TT-BTC, hướng tới các đội ngũ kỹ sư phần mềm kế toán, ERP và sàn thương mại điện tử B2B.

## 1. Bài toán và chân dung khách hàng

### Nỗi đau của thị trường và bằng chứng thực tế

Tại Việt Nam, kiểm tra tính hợp lệ của mã số thuế và hóa đơn đầu vào trước khi hạch toán là bước bắt buộc đối với mọi phần mềm kế toán, ERP và bộ phận tài chính doanh nghiệp. Nếu ghi nhận nhầm mã số thuế sai ký tự hoặc hóa đơn từ doanh nghiệp đã ngừng hoạt động, doanh nghiệp mua hàng có thể bị loại chi phí hợp lệ khi quyết toán thuế.

Quy mô bài toán thể hiện rõ qua ba nguồn số liệu thực tế sau:

1. **Tổng cục Thống kê Việt Nam, số liệu hết năm 2025:** Cả nước có **859.048 doanh nghiệp** đang hoạt động thực tế có kết quả sản xuất kinh doanh trong tổng số gần 1,1 triệu doanh nghiệp đăng ký. Riêng năm 2025 ghi nhận **195,1 nghìn doanh nghiệp thành lập mới** và **227,2 nghìn doanh nghiệp rút lui khỏi thị trường**, tăng 14,8% so với năm 2024. Tỷ lệ biến động lớn khiến việc chỉ lưu danh bạ tĩnh hoặc kiểm tra thủ công một lần không còn đáp ứng được nhu cầu kiểm soát rủi ro.
2. **Cục Thuế và Nghị định 70/2025/NĐ-CP:** Nghị định 70/2025/NĐ-CP có hiệu lực từ ngày 01/06/2025 đã sửa đổi, bổ sung **40/61 điều** của Nghị định 123/2020/NĐ-CP về hóa đơn, chứng từ, siết chặt quy trình xử lý hóa đơn sai sót và phân tích rủi ro gian lận. Tính đến giữa năm 2026, hệ thống hóa đơn điện tử toàn quốc đã tiếp nhận và xử lý hơn **25,6 tỷ hóa đơn**. Khối lượng dữ liệu hàng chục tỷ chứng từ khiến thao tác đối chiếu bằng tay tạo nút thắt lớn cho doanh nghiệp.
3. **DX Report 2024 khảo sát hơn 800 kỹ sư phần mềm:** Có tới **68% kỹ sư** cho biết trải nghiệm lập trình viên kém là lý do hàng đầu khiến họ từ bỏ một API. Trong khi đó, các cổng tra cứu công khai hiện nay được xây dựng phục vụ người dùng thao tác qua trình duyệt với mã captcha và giao diện HTML thay đổi bất ngờ, không có tài liệu OpenAPI, không có rate limit header rõ ràng và không có cam kết SLA để tích hợp tự động.

### Chân dung khách hàng mục tiêu

Sản phẩm tập trung vào hai nhóm người dùng chính:

- **Kỹ sư tích hợp tại công ty SaaS kế toán, phần mềm bán hàng và sàn B2B:** Cần một endpoint JSON ổn định, phản hồi dưới 150 ms, có mã lỗi tường minh và header kiểm soát lưu lượng để gắn thẳng vào biểu mẫu nhập hóa đơn. Họ chịu áp lực thời gian tích hợp nhanh và thường rời bỏ dịch vụ nếu mất quá nửa ngày để đọc tài liệu hoặc xử lý lỗi không nhất quán.
- **Kế toán trưởng và đội vận hành tài chính tại doanh nghiệp vừa và nhỏ:** Phải kiểm tra hàng trăm hóa đơn đầu vào mỗi tuần từ nhà cung cấp mới. Họ cần nhật ký đối chiếu có thể truy xuất lại theo mã giao dịch để phục vụ kiểm toán nội bộ, thay vì mở cổng web tra cứu từng mã số thuế rồi chụp màn hình lưu thủ công.

## 2. Mô hình kinh doanh và bảng giá khởi điểm

### Lựa chọn mô hình Freemium

Trong bảy mô hình kinh doanh API phổ biến, TaxCheck VN chọn mô hình **Freemium** với lý do thực tế từ đặc tính sản phẩm:

- Thuật toán kiểm tra cấu trúc mã số thuế và định dạng ký hiệu hóa đơn có chi phí tính toán thấp trên mỗi lượt gọi, nên mở một tầng miễn phí giúp hạ thấp rào cản dùng thử cho lập trình viên cá nhân và startup.
- Không giống mô hình Free thuần túy vốn thiếu nguồn thu để duy trì hạ tầng khi API là sản phẩm duy nhất, Freemium đặt ranh giới rõ ràng để chuyển đổi người dùng sang trả phí khi đưa vào vận hành thật.
- Để tránh rủi ro chi phí phình to khi tầng miễn phí quá rộng, bảng giá áp dụng đủ ba lớp giới hạn: giới hạn số lượng request theo tháng, giới hạn tốc độ theo phút qua `flask-limiter`, và khóa tính năng lưu lịch sử dài hạn cùng SLA ở các gói trả phí.

### Bảng giá khởi điểm với 3 tier

| Tiêu chí | Free | Growth | Scale |
| :--- | :--- | :--- | :--- |
| Giá thuê bao | 0 USD / tháng | 49 USD / tháng | 199 USD / tháng |
| Hạn mức hàng tháng | 500 request | 50.000 request | 300.000 request |
| Giá vượt hạn mức | Chặn mềm, cần nâng cấp | 0,80 USD / 1.000 request | 0,40 USD / 1.000 request |
| Giới hạn tốc độ | 10 request / phút | 120 request / phút | 600 request / phút |
| Lưu trữ lịch sử kiểm tra | 7 ngày | 90 ngày | 365 ngày |
| Quản lý khóa truy cập | 1 API key thử nghiệm | Tối đa 5 key cho dev và prod | Không giới hạn key và audit log |
| Hỗ trợ và SLA | Cộng đồng và tài liệu | Email phản hồi trong 24 giờ | Hỗ trợ ưu tiên và SLA 99,9% |

Gói **Growth** ở mức 49 USD/tháng được thiết kế làm tầng tạo doanh thu chủ lực cho doanh nghiệp vừa và nhỏ hoặc đội ngũ phần mềm mới thương mại hóa, trong khi gói **Scale** phục vụ các hệ thống ERP có lưu lượng ổn định và yêu cầu thời gian lưu trữ dữ liệu đối chiếu cả năm.

## 3. Chiến lược Go-to-Market

TaxCheck VN áp dụng chiến lược **Hybrid**, kết hợp **Product-Led Growth** ở tầng dưới và **Sales-Led Growth** ở tầng trên.

### Lý do lựa chọn mô hình Hybrid

Theo quy tắc phân tầng giao dịch, gói Growth 49 USD/tháng và gói Scale 199 USD/tháng đều nằm dưới ngưỡng 500 USD/tháng với chu kỳ ra quyết định ngắn hơn một tuần. Việc cử nhân viên kinh doanh gọi tư vấn cho từng khách hàng nhỏ sẽ làm chi phí bán hàng vượt quá giá trị hợp đồng năm. Do đó, toàn bộ luồng tiếp nhận từ trang tài liệu, đăng ký lấy `X-API-Key` đến gọi thử `POST /api/v1/verifications` phải hoàn tất tự phục vụ trong vài phút.

Ngược lại, khi một phần mềm kế toán hoặc chuỗi bán lẻ dùng vượt 80% hạn mức của gói Growth hoặc Scale, nhu cầu lúc này chuyển sang đàm phán giá theo sản lượng lớn, xuất hóa đơn hợp đồng năm và rà soát bảo mật. Đội kinh doanh sẽ chủ động tiếp cận dựa trên dữ liệu sử dụng thực tế từ bảng `api_events`.

### Case study tham chiếu: Algolia

**Algolia** là ví dụ điển hình vận hành thành công mô hình Hybrid trong kinh doanh API. Ở tầng dưới, Algolia mở gói Build miễn phí giúp hàng nghìn lập trình viên tích hợp tìm kiếm chỉ trong vài phút và tự nâng cấp lên gói trả tiền theo mức dùng. Ở tầng trên, đội ngũ bán hàng doanh nghiệp khai thác dữ liệu telemetry để nhận diện các tài khoản tăng trưởng nhanh và ký hợp đồng dài hạn. Theo phân tích của Sacra, khoảng **5% khách hàng lớn đóng góp xấp xỉ 80% tổng doanh thu** của Algolia, trong khi phễu tự phục vụ vẫn duy trì độ phủ rộng lớn với hơn **18.000 doanh nghiệp** và hơn **1,75 nghìn tỷ lượt truy vấn mỗi năm**.

## 4. Chỉ số đo lường, North Star Metric và mục tiêu 6 tháng đầu

### North Star Metric

North Star Metric được chọn là **Weekly Verified Entities by Repeat Teams**, tức số lượng mã số thuế và hóa đơn được xác thực thành công hàng tuần bởi các đội ngũ đã quay lại sử dụng từ tuần thứ hai trở đi. Chỉ số này đáp ứng bốn tiêu chí đánh giá chuẩn:

1. **Tính dẫn dắt doanh thu:** Khi số lượt xác thực của nhóm khách hàng dùng lặp tăng liên tục qua hai đến bốn tuần, tỷ lệ chạm ngưỡng 500 request của gói Free tăng theo và kéo doanh thu chuyển đổi sang gói Growth.
2. **Phản ánh giá trị người dùng nhận:** Chỉ số đo trực tiếp số chứng từ được kiểm tra trước khi hạch toán chứ không tính các lượt gọi lặp lại do lỗi hoặc thử nghiệm một lần rồi bỏ.
3. **Khả năng tác động theo nhóm đầu vào:** Đội kỹ thuật có thể tối ưu qua việc rút ngắn thời gian chạy request đầu tiên và giảm độ trễ; đội kinh doanh tác động qua chất lượng tài liệu và ví dụ mã nguồn.
4. **Tính dùng chung liên phòng ban:** Bộ phận sản phẩm theo dõi mức gắn kết, kỹ thuật theo dõi tải hệ thống thực và kinh doanh dùng để phát hiện khách hàng tiềm năng nâng cấp gói.

### Bộ 3 KPI và ngưỡng mục tiêu 6 tháng đầu

| Nhóm chỉ số | Tên KPI | Cách đo lường | Mục tiêu 6 tháng đầu |
| :--- | :--- | :--- | :--- |
| Trải nghiệm ban đầu | TTFHW | Thời gian từ lúc cấp API key đến response 201 đầu tiên | Dưới 5 phút |
| Tăng trưởng chuyển đổi | Free to Paid Conversion | Tỷ lệ tài khoản dùng Free nâng cấp lên Growth trong 90 ngày | 3% đến 5% |
| Độ tin cậy hệ thống | Server 5xx Error Rate | Tỷ lệ response 5xx trên tổng số request trong ngày tại `api_events` | Dưới 0,05% |

Các ngưỡng trên bám sát chuẩn tham chiếu B2B API: tỷ lệ chuyển đổi 2% đến 5% của các nền tảng self-serve và mức lỗi 5xx dưới 0,05% để không làm gián đoạn luồng nhập liệu hóa đơn của khách hàng.

## 5. Phân tích rủi ro và bài toán kinh tế hạ tầng

### Ba rủi ro lớn nhất và phương án đối phó

1. **Rủi ro kỹ thuật: Sai lệch dữ liệu trạng thái doanh nghiệp theo thời gian thực.** Kiểm tra checksum modulo-11 chỉ xác nhận tính đúng đắn về mặt cấu trúc toán học chứ chưa khẳng định doanh nghiệp còn đang hoạt động tại thời điểm xuất hóa đơn, trong khi việc truy vấn trực tiếp nguồn công khai bên ngoài dễ bị giới hạn tốc độ hoặc gián đoạn. Phương án đối phó là tách hai tầng kiểm tra: tầng edge thực hiện xác thực cú pháp và checksum trong vài mili-giây, tầng nền đồng bộ danh mục doanh nghiệp rủi ro vào cache nội bộ với thời gian sống TTL rõ ràng kèm timestamp cập nhật trong mỗi response.
2. **Rủi ro thị trường: Các hãng phần mềm hóa đơn điện tử lớn tích hợp sẵn tính năng tương tự.** Các hệ sinh thái lớn như MISA, Viettel hoặc VNPT đã gắn sẵn công cụ tra cứu vào phần mềm kế toán đóng gói. Phương án đối phó là không cạnh tranh trực diện vào người dùng cuối của phần mềm đóng gói, mà phục vụ phân khúc hệ thống ERP nội bộ, sàn thương mại điện tử và startup SaaS cần API độc lập, tài liệu rõ ràng và tích hợp trong 15 phút.
3. **Rủi ro pháp lý: Tuân thủ bảo vệ dữ liệu và quy định hóa đơn mới.** Việc lưu trữ thông tin chứng từ liên quan trực tiếp đến **Nghị định 13/2023/NĐ-CP** về bảo vệ dữ liệu cá nhân và **Nghị định 70/2025/NĐ-CP** về hóa đơn điện tử. Phương án đối phó là chỉ lưu mã số thuế tổ chức, ký hiệu hóa đơn, giá trị tổng và trạng thái kiểm tra; tuyệt đối loại bỏ email, số điện thoại hay thông tin cá nhân khỏi bảng log `api_events`, đồng thời áp dụng cơ chế xóa dữ liệu tự động theo đúng thời hạn cam kết của từng gói cước.

### Tham chiếu Bruno Pedro và câu hỏi: Liệu mô hình có đủ chi trả hạ tầng?

Theo cuốn **Building an API Product** của tác giả **Bruno Pedro** do Packt Publishing xuất bản năm 2024, một API chỉ thực sự trở thành sản phẩm thương mại bền vững khi kết hợp đồng bộ giữa lớp kiểm soát vận hành như xác thực, giới hạn lưu lượng, ghi nhận nhật ký sử dụng ở Chương 3 và quy trình chuẩn hóa phát triển từ đặc tả OpenAPI cùng kỹ thuật thử nghiệm ở Chương 9. Để trả lời câu hỏi cốt lõi xem doanh thu thu về có đủ chi trả chi phí hạ tầng hay không, ta bóc tách chi phí vận hành thực tế cho giai đoạn 6 tháng đầu như sau:

**Chi phí hạ tầng cố định hàng tháng cho cụm chạy ổn định mức 5 triệu request/tháng:**

- Hai máy chủ ứng dụng Flask 2 vCPU, 4 GB RAM đặt sau load balancer: 48 USD / tháng.
- Cơ sở dữ liệu PostgreSQL quản lý tập trung kèm sao lưu hàng ngày: 20 USD / tháng.
- Bộ nhớ đệm Redis phục vụ rate limiting phân tán và cache kết quả tra cứu: 15 USD / tháng.
- Hệ thống lưu trữ log, sao lưu và giám sát lỗi: 17 USD / tháng.
- **Tổng chi phí cố định:** **100 USD / tháng**.

**Chi phí biên trên mỗi 1.000 request:** Với payload JSON nhỏ hơn 1 KB và thao tác tính toán CPU thuần túy kèm ghi một dòng log bất đồng bộ, chi phí băng thông và lưu trữ chỉ ở mức khoảng **0,004 USD / 1.000 request**.

**Đối chiếu doanh thu và điểm hòa vốn hạ tầng:**

- Một khách hàng gói **Growth** trả 49 USD/tháng cho tối đa 50.000 request phát sinh chi phí biên khoảng **0,20 USD**, để lại phần đóng góp ròng **48,80 USD/tháng**.
- Một khách hàng gói **Scale** trả 199 USD/tháng cho 300.000 request phát sinh chi phí biên khoảng **1,20 USD**, để lại phần đóng góp ròng **197,80 USD/tháng**.
- Giả sử có 200 tài khoản Free sử dụng trung bình 250 request/tháng, tổng lưu lượng miễn phí là 50.000 request/tháng nhưng chỉ tốn **0,20 USD** chi phí biên nhờ cơ chế giới hạn 10 request/phút chặn lạm dụng.

Từ phép tính trên, chỉ cần **3 khách hàng trả phí gói Growth** tương ứng doanh thu **147 USD/tháng**, sản phẩm đã vượt ngưỡng hòa vốn **100,40 USD/tháng** để chi trả toàn bộ hạ tầng cho cả người dùng trả phí lẫn 200 tài khoản Free. Khi đạt mốc mục tiêu 6 tháng đầu là 15 khách Growth và 2 khách Scale, doanh thu đạt **1.133 USD/tháng** trên tổng chi phí hạ tầng dưới **110 USD/tháng**, đạt biên lợi nhuận gộp hạ tầng trên **90%**, đủ dư địa tái đầu tư cho nâng cấp dữ liệu thời gian thực và hỗ trợ kỹ thuật.
