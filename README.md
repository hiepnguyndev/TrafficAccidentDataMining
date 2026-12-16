# Kho dữ liệu & khai phá dữ liệu tai nạn giao thông đường bộ Việt Nam

**Đề tài:** Ứng dụng Decision Tree và K-Means trong phân tích mức độ nghiêm trọng và phân nhóm tai nạn giao thông đường bộ tại Việt Nam. Luật kết hợp (Apriori) là phần phụ.

## 1. Giới thiệu

Hệ thống đọc 3 file Excel gốc, làm sạch, nạp vào kho dữ liệu hình sao trên SQL Server, rồi khai phá dữ liệu và trình bày kết quả trên giao diện Streamlit. Phân tích OLAP làm riêng trên Visual Studio.

```
data/raw/*.xlsx → Extract → Clean → Transform → Load → SQL Server → OLAP
                                                                  → Decision Tree, K-Means, Apriori
```

**Công nghệ:** Python, pandas, scikit-learn, mlxtend, SQLAlchemy, SQL Server, Streamlit.

## 2. Cấu trúc dự án

```
TrafficAccidentDataMining/
├─ app.py                  # Ứng dụng Streamlit: giao diện và nội dung từng trang
├─ khai_pha_tai_nan.ipynb  # Notebook đi từng bước: cài đặt, xử lý, nạp kho, khai phá
├─ requirements.txt
├─ .streamlit/config.toml  # Màu sắc, cỡ chữ
├─ data/
│  ├─ tao_kho.sql          # Script tạo CSDL (chạy trên SSMS ở bước 3)
│  ├─ raw/                 # 3 file Excel gốc (2020, 2021, 8 tháng 2022)
│  └─ processed/           # tai_nan_da_xu_ly.csv (sinh ra khi chạy ETL)
├─ etl/
│  └─ etl.py               # Cấu hình kết nối, cấu trúc kho, 4 bước ETL
└─ mining/
   ├─ preprocess.py        # Tiền xử lý dùng chung
   ├─ decision_tree.py     # Phân lớp mức độ nghiêm trọng, rút luật
   ├─ predict.py           # Hệ dự đoán nguy cơ có người chết
   ├─ kmeans.py            # Phân nhóm vụ tai nạn
   └─ association_rules.py # Apriori (phần phụ)
```

## 3. Quy trình chạy từng bước

Mọi lệnh đều chạy trong PowerShell, tại thư mục gốc dự án (nơi có file `app.py`).

### Bước 1. Chuẩn bị

Máy cần có:

- Python 3.10 trở lên
- SQL Server đang chạy (đã cài sẵn)
- 3 file trong `data/raw/`: `tai_nan_2020.xlsx`, `tai_nan_2021.xlsx`, `tai_nan_8T2022.xlsx`

Kiểm tra:

```powershell
python --version
Get-Service MSSQL*
dir data\raw
```

### Bước 2. Cài thư viện

```powershell
python -m pip install -r requirements.txt
```

Chỉ cần làm một lần. Máy đã cài đủ thư viện thì bỏ qua bước này.

### Bước 3. Tạo CSDL trên SSMS

1. Mở SSMS, kết nối với Server name `localhost\DWDM`, chọn **Windows Authentication**. Nếu báo lỗi chứng chỉ thì tích **Trust server certificate**.
2. Chọn **File → Open → File**, mở `data/tao_kho.sql` trong thư mục dự án.
3. Bấm **Execute** (F5). Script tạo database `TaiNanGT_DW`, 3 schema (`stg`, `dw`, `mining`), các bảng và view `dw.vw_TaiNan_Flat`.
4. Chuột phải vào **Databases → Refresh**, mở `TaiNanGT_DW` để kiểm tra: có 16 bảng (11 bảng `dw`, 5 bảng `mining`) và 1 view.

Các bảng lúc này còn trống, dữ liệu được nạp ở bước 6. Bảng `stg.TaiNan_Raw` cũng được tạo ở bước đó.

Script chỉ chạy một lần. Chạy lại khi bảng đã có sẽ báo lỗi `There is already an object named ...`.

### Bước 4. Kết nối ứng dụng với CSDL

Thông tin kết nối nằm trong `CAU_HINH` ở đầu file `etl/etl.py`, chỉ cần sửa một lần:

```python
"server": os.getenv("SQLSERVER_HOST", r"localhost\DWDM"),
"database": os.getenv("SQLSERVER_DB", "TaiNanGT_DW"),
```

- `server` phải giống ô **Server name** đã dùng trong SSMS. Đã điền sẵn `localhost\DWDM`, chạy trên máy khác thì sửa lại. Giữ chữ `r` trước dấu nháy.
- `database` là tên CSDL đã tạo ở bước 3.
- Ứng dụng đăng nhập bằng tài khoản Windows hiện tại, không cần mật khẩu.

Kiểm tra kết nối:

```powershell
python -c "from etl import etl; etl.get_engine().connect(); print('Ket noi thanh cong')"
```

### Bước 5. Mở ứng dụng

```powershell
python -m streamlit run app.py
```

Trình duyệt mở `http://localhost:8501`. 

### Bước 6. Nạp dữ liệu vào kho

1. Mở trang **Quản lý dữ liệu** ở menu bên trái. Trang hiện "Đã kết nối" là đã nối được với CSDL.
2. Bấm **Nạp dữ liệu**, chờ đến khi hiện "Kho đang có 32.900 vụ tai nạn".

> Nạp lại sẽ xóa dữ liệu kho và các kết quả phân tích đã lưu, rồi nạp từ đầu.

Có thể nạp bằng lệnh thay cho giao diện. Nếu ứng dụng đang mở thì bấm **Làm mới** sau khi lệnh chạy xong.

```powershell
python -m etl.etl
```

### Bước 7. Xem kết quả phân tích

Mở trang nào thì kết quả của trang đó tự hiện, không cần bấm chạy.

| Trang | Nội dung | Kỹ thuật |
|---|---|---|
| Tổng quan | Số vụ, số người chết và bị thương; diễn biến theo tháng, giờ, tỉnh, lỗi, loại đường, phương tiện. Lọc được theo năm và vùng | Thống kê |
| Yếu tố nghiêm trọng | Hoàn cảnh dễ có người chết nhất, yếu tố ảnh hưởng, độ tin cậy của mô hình, toàn bộ luật | Decision Tree |
| Dự đoán nguy cơ | Khả năng có người chết theo hoàn cảnh nhập vào, nhóm vụ tương tự, lỗi thường gặp | Decision Tree, K-Means, thống kê |
| Phân nhóm tai nạn | Các cụm vụ tai nạn, đặc điểm và tỷ lệ có người chết của từng cụm | K-Means |
| Luật kết hợp | Các yếu tố thường đi cùng nhau | Apriori |

Muốn đổi tham số thì mở mục **Tùy chỉnh** ở đầu trang, kết quả tự tính lại. Căn cứ chọn độ sâu của cây và số cụm nằm ở cuối mỗi trang.

### Bước 8. Lưu kết quả

Bấm **Lưu kết quả vào SQL Server** ở cuối các trang Yếu tố nghiêm trọng, Phân nhóm tai nạn và Luật kết hợp.

Phân tích OLAP được làm riêng trên Visual Studio, lấy dữ liệu từ các bảng `dw` của kho này.

### Bước 9. Kiểm tra kết quả đã lưu

Chạy trong SSMS:

```sql
USE TaiNanGT_DW;
SELECT COUNT(*) FROM dw.FactTaiNan;                  -- 32.900
SELECT * FROM mining.ModelRun ORDER BY RunID DESC;   -- mỗi lần bấm Lưu là 1 dòng
```

### Bước 10. Dừng và mở lại

Nhấn `Ctrl+C` trong terminal để dừng. Dữ liệu vẫn còn trong SQL Server, lần sau chỉ cần:

```powershell
python -m streamlit run app.py
```

### Chạy bằng notebook

Notebook `khai_pha_tai_nan.ipynb` làm cùng quy trình nhưng tách thành từng ô nhỏ, có giải thích và kết quả ngay bên dưới. Phù hợp để xem cách làm hoặc trình bày.

1. Làm xong bước 1 đến bước 4 ở trên.
2. Mở file bằng VS Code (cần tiện ích Python và Jupyter), chọn kernel là Python đã cài thư viện.
3. Bấm **Run All**, hoặc chạy từng ô bằng Shift + Enter.

Chạy cả notebook không xóa dữ liệu: chỉ nạp kho khi kho đang trống, và chỉ lưu kết quả khai phá khi đặt `LUU = True`.

## 4. Các bước ETL

| Bước | Việc làm | Số dòng còn lại |
|---|---|---|
| Extract | Đọc sheet `DSTN` của từng file, lưu bản thô vào `stg.TaiNan_Raw` | 33.086 |
| Clean | Chuẩn hóa chữ, sửa kiểu dữ liệu | 33.086 |
| | Bỏ 162 dòng thiếu ngày, giờ hoặc tỉnh | 32.924 |
| | Bỏ 24 dòng trùng | 32.900 |
| | Điền "Không rõ" cho ô thiếu | 32.900 |
| Transform | Tạo khung giờ, vùng, nhóm đường, nhóm lỗi, mức độ...; lưu file CSV vào `data/processed/` | 32.900 |
| Load | Nạp 10 bảng chiều, rồi nạp bảng fact | 32.900 |

## 5. Cấu trúc kho (SQL Server)

| Schema | Bảng | Vai trò |
|---|---|---|
| `stg` | TaiNan_Raw | Dữ liệu thô vừa đọc (lưu vết) |
| `dw` | FactTaiNan | Mỗi dòng 1 vụ; độ đo: số người chết, bị thương, thương nặng, số vụ |
| `dw` | DimThoiGian, DimGio, DimDiaDiem, DimLoaiDuong, DimPhuongTien, DimHinhThucVaCham, DimThoiTiet, DimNguyenNhan, DimDieuKienDuong, DimMucDo | 10 bảng chiều (star schema) |
| `dw` | vw_TaiNan_Flat | View nối fact với các chiều |
| `mining` | ModelRun | Mỗi lần lưu kết quả là 1 dòng |
| `mining` | TreeRule, ClusterResult, ClusterProfile, AssociationRule | Kết quả khai phá, tham chiếu ModelRun qua `RunID` |

## 6. Kết quả tham khảo

Chạy trên 24.071 vụ có đủ thông tin. Số liệu có thể lệch nhẹ nếu dùng phiên bản thư viện khác.

**Decision Tree** (`max_depth = 5`, `min_samples_leaf = 50`, kiểm định chéo 5 phần):

| Accuracy | Baseline | F1 lớp Nghiêm trọng+ | Recall lớp Nghiêm trọng+ | Số luật |
|---|---|---|---|---|
| 61,6% | 55,4% | 0,536 | 49,8% | 25 |

Accuracy chỉ cao hơn baseline khoảng 6 điểm phần trăm, nên các luật phù hợp để mô tả xu hướng hơn là dự đoán từng vụ.

**K-Means:**

| k | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|
| Silhouette | 0,175 | 0,192 | 0,217 | 0,192 | 0,208 | **0,246** | 0,234 |

Giao diện đặt sẵn k = 5, còn Silhouette cao nhất ở k = 7.

**Apriori** (support 0,03; confidence 0,5; lift 1,1; tối đa 4 mục; vế phải "Nghiêm trọng+"): 1.133 tập phổ biến, 66 luật.

## Hệ dự đoán nguy cơ

Trang **Dự đoán nguy cơ** trả lời: nếu tai nạn xảy ra trong hoàn cảnh này thì khả năng có người chết là bao nhiêu. Hệ không dự đoán tai nạn có xảy ra hay không.

- **Đầu vào:** tỉnh, giờ, tháng, phương tiện, loại đường, thời tiết, dạng đường, mặt đường.
- **Decision Tree** (Gini, `min_samples_leaf = 50`, không giới hạn độ sâu): xác suất, yếu tố tác động, điều kiện của lá. Đây là cây riêng, khác cây ở trang Yếu tố nghiêm trọng.
- **K-Means** (k chọn theo Silhouette, chỉ dùng hoàn cảnh): nhóm vụ tương tự.
- **Lỗi thường gặp:** thống kê, không phải dự đoán.
- **Mức nguy cơ:** Thấp dưới 35%, Trung bình 35-55%, Cao trên 55% (quy ước của đề tài).

Đánh giá theo thời gian (học 80% vụ đầu, kiểm tra 4.815 vụ sau, từ 14/06/2021):

| | AUC | Accuracy | Mức cơ sở | Recall |
|---|---|---|---|---|
| Có tỉnh | 0,675 | 62,0% | 53,7% | 55,4% |
| Không tỉnh | 0,616 | 58,0% | 53,7% | 42,3% |

**Giới hạn:** tỷ lệ giữa các tỉnh chênh rất lớn, nhiều khả năng do cách ghi nhận khác nhau. Xác suất ở hai đầu lệch thực tế khoảng 10 điểm phần trăm. Kết quả chỉ để tham khảo.

## 7. Lỗi thường gặp

| Thông báo | Nguyên nhân | Cách xử lý |
|---|---|---|
| `Cannot open database "TaiNanGT_DW"` | Chưa tạo CSDL | Chạy `data/tao_kho.sql` trên SSMS (bước 3) |
| `Data source name not found and no default driver specified` | Tên driver không khớp driver đã cài | Xem driver đã cài bằng `Get-OdbcDriver`, rồi sửa `driver` trong `CAU_HINH` ở `etl/etl.py` |
| `Login timeout expired`, `Server is not found or not accessible` | Sai tên server hoặc dịch vụ chưa chạy | Xem lại bước 4, bật dịch vụ trong `services.msc`. Named instance cần thêm dịch vụ SQL Server Browser |
| `Login failed for user` | Tài khoản Windows chưa được cấp quyền trên SQL Server | Cấp quyền cho tài khoản trong SSMS (Security → Logins) |
| `CREATE DATABASE permission denied` | Tài khoản thiếu quyền | Dùng tài khoản có vai trò `dbcreator` hoặc `sysadmin` |
| `No module named 'etl'` | Chạy lệnh sai thư mục | Chuyển về thư mục gốc dự án |
| `Permission denied` với file CSV | File đang mở trong Excel | Đóng file rồi chạy lại ETL |
| `Port 8501 is already in use` | Cổng đang bị chiếm | `python -m streamlit run app.py --server.port 8502` |

## 8. Ghi chú dữ liệu

- Dữ liệu sau làm sạch trải từ 15/12/2019 đến 14/08/2022.
- Các cột cá nhân (họ tên, ngày sinh, số điện thoại, biển số) không được đọc vào hệ thống.
- Sheet TPHCM và QL1 trong file 2021 là tập con của sheet DSTN nên chỉ đọc DSTN.
- Mức độ nghiêm trọng tính từ số người chết: 0 = Nhẹ, 1 = Nghiêm trọng, từ 2 trở lên = Rất nghiêm trọng+. Decision Tree dùng bản 2 mức: Nhẹ / Nghiêm trọng+.
- File 8T2022 thiếu thông tin phương tiện, lỗi, thời tiết, nên mặc định khai phá chỉ dùng các vụ có đủ thông tin.
