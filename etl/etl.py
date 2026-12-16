# -*- coding: utf-8 -*-
"""
etl/etl.py  -  XỬ LÝ DỮ LIỆU VÀ NẠP KHO (ETL)
=====================================================================
File này làm 3 việc, theo đúng thứ tự trong một hệ thống kho dữ liệu:

  A. KẾT NỐI + KHAI BÁO CẤU TRÚC KHO  (SQL Server, schema stg / dw / mining)
  B. 4 BƯỚC ETL:
        1) extract()    : đọc 3 file Excel gốc
        2) clean()      : LÀM SẠCH   (chuẩn hóa chữ, sửa kiểu dữ liệu, bỏ trùng, xử lý thiếu)
        3) transform()  : BIẾN ĐỔI   (gom nhóm, tạo cột mới: khung giờ, vùng, mức độ...)
        4) load()       : NẠP KHO    (bảng chiều -> bảng fact)
  C. TRUY VẤN KHO: câu SQL "bảng phẳng" để khai phá và OLAP đọc ra.

Có thể chạy thẳng bằng:  python -m etl.etl   (chạy cả quy trình, không cần giao diện)
"""
import os                      # đọc biến môi trường (mật khẩu SQL Server)
import unicodedata             # chuẩn hóa Unicode tiếng Việt (NFC)
from pathlib import Path       # làm việc với đường dẫn file

import numpy as np             # xử lý số
import pandas as pd            # xử lý bảng dữ liệu
import sqlalchemy as sa        # giao tiếp với SQL Server
from sqlalchemy.engine import URL

# =====================================================================
# A. CẤU HÌNH + KẾT NỐI SQL SERVER
# =====================================================================

GOC = Path(__file__).resolve().parent.parent      # thư mục gốc dự án (cha của thư mục etl)
THU_MUC_RAW = GOC / "data" / "raw"                # nơi để 3 file xlsx gốc
THU_MUC_PROCESSED = GOC / "data" / "processed"    # nơi lưu dữ liệu sau xử lý

# >>> SỬA Ở ĐÂY cho đúng máy của bạn <<<
# Mỗi giá trị có thể đặt bằng biến môi trường, nếu không có thì dùng giá trị mặc định bên phải.
CAU_HINH = {
    "server": os.getenv("SQLSERVER_HOST", r"localhost\DWDM"),  # tên server, giống ô Server name trong SSMS
    "database": os.getenv("SQLSERVER_DB", "TaiNanGT_DW"),      # tên CSDL sẽ được tạo
    "driver": os.getenv("SQLSERVER_DRIVER", "ODBC Driver 17 for SQL Server"),
    "windows_auth": os.getenv("SQLSERVER_WINDOWS_AUTH", "1") == "1",  # 1 = đăng nhập Windows
    "user": os.getenv("SQLSERVER_USER", "sa"),                 # chỉ dùng khi windows_auth = 0
    "password": os.getenv("SQLSERVER_PASSWORD", ""),
}


def _url(database):
    """Tạo chuỗi kết nối tới 1 database của SQL Server."""
    c = CAU_HINH
    # Ghép các thông số thành chuỗi ODBC
    chuoi = f"DRIVER={{{c['driver']}}};SERVER={c['server']};DATABASE={database};"
    if c["windows_auth"]:
        chuoi += "Trusted_Connection=yes;"                     # dùng tài khoản Windows hiện tại
    else:
        chuoi += f"UID={c['user']};PWD={c['password']};"       # dùng tài khoản SQL (vd: sa)
    chuoi += "TrustServerCertificate=yes;"                     # bỏ qua lỗi chứng chỉ (ODBC 18)
    return URL.create("mssql+pyodbc", query={"odbc_connect": chuoi})


def get_engine():
    """Trả về 'engine' - đối tượng giữ kết nối tới CSDL của đồ án."""
    # fast_executemany=True giúp ghi hàng chục nghìn dòng nhanh hơn nhiều
    return sa.create_engine(_url(CAU_HINH["database"]), fast_executemany=True)


# =====================================================================
# A2. CẤU TRÚC KHO DỮ LIỆU (khai báo bằng SQLAlchemy -> tự sinh lệnh CREATE TABLE)
# =====================================================================
md = sa.MetaData()      # "sổ đăng ký" chứa mọi bảng được khai báo bên dưới


def U(n=100):
    """Cột chữ có dấu tiếng Việt (NVARCHAR) - bắt buộc dùng Unicode để không mất dấu."""
    return sa.Unicode(n)


# ---- Các BẢNG CHIỀU (dimension) ----
# Cấu trúc:  "Tên bảng": ( "Tên cột khóa", "cột khóa lấy từ dữ liệu (None = SQL Server tự đánh số)",
#                          [ (cột trong DB, cột trong DataFrame, kiểu dữ liệu), ... ] )
CHIEU = {
    "DimThoiGian": ("DateKey", "date_key", [
        ("Ngay", "ngay", sa.Date), ("Thang", "thang", sa.Integer), ("Quy", "quy", sa.Integer),
        ("Nam", "nam", sa.Integer), ("Thu", "thu", U(20)), ("CuoiTuan", "cuoi_tuan", U(20))]),
    "DimGio": ("GioKey", "gio", [
        ("KhungGio", "khung_gio", U(30)), ("BanDem", "ban_dem", U(20))]),
    "DimDiaDiem": ("DiaDiemKey", None, [
        ("Tinh", "tinh", U(60)), ("Vung", "vung", U(20))]),
    "DimLoaiDuong": ("LoaiDuongKey", None, [
        ("LoaiDuongGoc", "loai_duong", U(60)), ("NhomDuong", "nhom_duong", U(40)),
        ("NoiThi", "noi_thi", U(30))]),
    "DimPhuongTien": ("PhuongTienKey", None, [("NhomPT", "nhom_pt", U(60))]),
    "DimHinhThucVaCham": ("HinhThucKey", None, [("HinhThuc", "hinh_thuc", U(60))]),
    "DimThoiTiet": ("ThoiTietKey", None, [
        ("ThoiTietGoc", "thoi_tiet", U(60)), ("NhomThoiTiet", "nhom_thoi_tiet", U(40))]),
    "DimNguyenNhan": ("NguyenNhanKey", None, [
        ("LoiGoc", "loi_goc", U(500)), ("NhomLoi", "nhom_loi", U(60))]),
    "DimDieuKienDuong": ("DieuKienKey", None, [
        ("DangDuong", "dang_duong", U(60)), ("MatDuong", "mat_duong", U(60)),
        ("MatDo", "mat_do", U(40))]),
    "DimMucDo": ("MucDoKey", None, [
        ("PhanLoaiGoc", "phan_loai", U(60)), ("MucDo2", "muc_do2", U(30)),
        ("MucDo3", "muc_do3", U(40))]),
}

# Vòng lặp tạo luôn 10 bảng chiều từ khai báo ở trên (đỡ phải viết 10 lần)
for ten, (khoa, cot_khoa, cot) in CHIEU.items():
    sa.Table(
        ten, md,
        # cột khóa chính; nếu cot_khoa = None thì SQL Server tự tăng (IDENTITY)
        sa.Column(khoa, sa.Integer, primary_key=True, autoincrement=(cot_khoa is None)),
        *[sa.Column(c_db, kieu) for c_db, _, kieu in cot],   # các cột mô tả
        schema="dw")

# ---- BẢNG FACT: mỗi dòng = 1 vụ tai nạn ----
sa.Table(
    "FactTaiNan", md,
    sa.Column("TaiNanKey", sa.Integer, primary_key=True, autoincrement=True),
    # khóa ngoại trỏ tới 10 bảng chiều
    *[sa.Column(khoa, sa.Integer, sa.ForeignKey(f"dw.{ten}.{khoa}")) for ten, (khoa, _, _) in CHIEU.items()],
    # các độ đo (số liệu để cộng, đếm, trung bình)
    sa.Column("SoNguoiChet", sa.Integer), sa.Column("SoNguoiBiThuong", sa.Integer),
    sa.Column("SoThuongNang", sa.Integer), sa.Column("SoVu", sa.Integer),
    sa.Column("NguonFile", U(40)),                     # vụ này lấy từ file nào
    schema="dw")

# ---- Các BẢNG LƯU KẾT QUẢ KHAI PHÁ (schema mining) ----
sa.Table("ModelRun", md,                               # mỗi lần chạy thuật toán = 1 dòng
         sa.Column("RunID", sa.Integer, primary_key=True, autoincrement=True),
         sa.Column("ThuatToan", U(40)), sa.Column("ThamSo", U(1000)),
         sa.Column("KetQua", U(1000)), sa.Column("ThoiGian", sa.DateTime, server_default=sa.func.now()),
         schema="mining")
sa.Table("TreeRule", md,                               # luật rút ra từ Decision Tree
         sa.Column("ID", sa.Integer, primary_key=True, autoincrement=True),
         sa.Column("RunID", sa.Integer, sa.ForeignKey("mining.ModelRun.RunID")),
         sa.Column("Luat", U(1000)), sa.Column("SoVu", sa.Integer),
         sa.Column("TyLeNghiemTrong", sa.Float), schema="mining")
sa.Table("ClusterResult", md,                          # mỗi vụ thuộc cụm nào (K-Means)
         sa.Column("ID", sa.Integer, primary_key=True, autoincrement=True),
         sa.Column("RunID", sa.Integer, sa.ForeignKey("mining.ModelRun.RunID")),
         sa.Column("TaiNanKey", sa.Integer), sa.Column("ClusterID", sa.Integer), schema="mining")
sa.Table("ClusterProfile", md,                         # đặc điểm từng cụm
         sa.Column("ID", sa.Integer, primary_key=True, autoincrement=True),
         sa.Column("RunID", sa.Integer, sa.ForeignKey("mining.ModelRun.RunID")),
         sa.Column("ClusterID", sa.Integer), sa.Column("SoVu", sa.Integer),
         sa.Column("TyLe", sa.Float), sa.Column("ChetTrungBinh", sa.Float),
         sa.Column("BiThuongTrungBinh", sa.Float), sa.Column("TyLeNghiemTrong", sa.Float),
         sa.Column("MoTa", U(500)), schema="mining")
sa.Table("AssociationRule", md,                        # luật kết hợp (Apriori)
         sa.Column("ID", sa.Integer, primary_key=True, autoincrement=True),
         sa.Column("RunID", sa.Integer, sa.ForeignKey("mining.ModelRun.RunID")),
         sa.Column("VeTrai", U(500)), sa.Column("VePhai", U(200)),
         sa.Column("Support", sa.Float), sa.Column("Confidence", sa.Float),
         sa.Column("Lift", sa.Float), schema="mining")

# ---- Câu SQL "bảng phẳng": nối bảng fact với các bảng chiều thành 1 bảng rộng ----
# Dùng cho cả OLAP lẫn khai phá. Tên cột đầu ra viết thường để dùng thẳng trong pandas.
FLAT_SQL = """
SELECT f.TaiNanKey AS tai_nan_key, t.Ngay AS ngay, t.Thang AS thang, t.Quy AS quy, t.Nam AS nam,
       t.Thu AS thu, t.CuoiTuan AS cuoi_tuan, f.GioKey AS gio, g.KhungGio AS khung_gio,
       g.BanDem AS ban_dem, d.Tinh AS tinh, d.Vung AS vung, l.NhomDuong AS nhom_duong,
       l.NoiThi AS noi_thi, l.LoaiDuongGoc AS loai_duong, p.NhomPT AS nhom_pt, h.HinhThuc AS hinh_thuc,
       w.NhomThoiTiet AS nhom_thoi_tiet, n.NhomLoi AS nhom_loi, k.DangDuong AS dang_duong,
       k.MatDuong AS mat_duong, k.MatDo AS mat_do, m.MucDo2 AS muc_do2, m.MucDo3 AS muc_do3,
       f.SoNguoiChet AS chet, f.SoNguoiBiThuong AS bi_thuong, f.SoThuongNang AS thuong_nang,
       f.NguonFile AS nguon
FROM dw.FactTaiNan f
JOIN dw.DimThoiGian t       ON f.DateKey = t.DateKey
JOIN dw.DimGio g            ON f.GioKey = g.GioKey
JOIN dw.DimDiaDiem d        ON f.DiaDiemKey = d.DiaDiemKey
JOIN dw.DimLoaiDuong l      ON f.LoaiDuongKey = l.LoaiDuongKey
JOIN dw.DimPhuongTien p     ON f.PhuongTienKey = p.PhuongTienKey
JOIN dw.DimHinhThucVaCham h ON f.HinhThucKey = h.HinhThucKey
JOIN dw.DimThoiTiet w       ON f.ThoiTietKey = w.ThoiTietKey
JOIN dw.DimNguyenNhan n     ON f.NguyenNhanKey = n.NguyenNhanKey
JOIN dw.DimDieuKienDuong k  ON f.DieuKienKey = k.DieuKienKey
JOIN dw.DimMucDo m          ON f.MucDoKey = m.MucDoKey
"""


def tao_database():
    """Tạo database (nếu chưa có) rồi tạo schema + bảng + view. Trả về engine."""
    # Bước 1: kết nối vào database hệ thống 'master' để tạo database mới
    master = sa.create_engine(_url("master"), isolation_level="AUTOCOMMIT")
    with master.connect() as conn:
        # IF DB_ID(...) IS NULL: chỉ tạo khi database chưa tồn tại
        conn.execute(sa.text(f"IF DB_ID('{CAU_HINH['database']}') IS NULL "
                             f"CREATE DATABASE [{CAU_HINH['database']}]"))
    # Bước 2: kết nối vào database vừa tạo và tạo bảng
    engine = get_engine()
    tao_bang(engine)
    return engine


def tao_bang(engine):
    """Tạo 3 schema, toàn bộ bảng đã khai báo ở trên, và view bảng phẳng."""
    la_sqlserver = engine.dialect.name == "mssql"     # (cho phép kiểm thử bằng CSDL khác)
    if la_sqlserver:
        with engine.begin() as conn:
            for schema in ("stg", "dw", "mining"):    # stg = dữ liệu thô, dw = kho, mining = kết quả khai phá
                conn.execute(sa.text(f"IF SCHEMA_ID('{schema}') IS NULL EXEC('CREATE SCHEMA {schema}')"))
    md.create_all(engine)                              # tạo các bảng chưa tồn tại
    if la_sqlserver:
        with engine.begin() as conn:                   # tạo (hoặc cập nhật) view bảng phẳng
            conn.execute(sa.text("CREATE OR ALTER VIEW dw.vw_TaiNan_Flat AS " + FLAT_SQL))


def xoa_kho(conn):
    """Xóa sạch dữ liệu kho + kết quả khai phá (để nạp lại từ đầu). Xóa bảng con trước, bảng cha sau."""
    for bang in reversed(md.sorted_tables):            # sorted_tables: bảng cha trước -> đảo lại
        conn.execute(bang.delete())


def ghi_run(engine, thuat_toan, tham_so, ket_qua):
    """Ghi 1 dòng vào mining.ModelRun, trả về RunID để các bảng kết quả khác tham chiếu."""
    bang = md.tables["mining.ModelRun"]
    with engine.begin() as conn:
        kq = conn.execute(bang.insert().values(ThuatToan=thuat_toan, ThamSo=str(tham_so)[:1000],
                                               KetQua=str(ket_qua)[:1000]))
        return kq.inserted_primary_key[0]              # RunID vừa được tạo


# =====================================================================
# B1. EXTRACT - ĐỌC DỮ LIỆU TỪ 3 FILE EXCEL
# =====================================================================

# Các cột cần lấy: tên_cột_ngắn : "Tiêu đề trong Excel (nhóm|cột con)"
# Các cột cá nhân (họ tên, SĐT, biển số, ngày sinh...) KHÔNG nằm ở đây => không bao giờ vào kho.
CAC_COT_CAN = {
    "gio": "Thời gian xảy ra tai nạn", "ngay": "Ngày xảy ra tai nạn",
    "tinh": "Địa điểm xảy ra tai nạn|Tỉnh/Thành phố", "quan_huyen": "Địa điểm xảy ra tai nạn|Quận/Huyện",
    "loai_duong": "Địa điểm xảy ra tai nạn|Loại đường", "dia_diem": "Địa điểm xảy ra tai nạn|Địa điểm",
    "chet": "Số người chết và bị thương|Số người chết", "bi_thuong": "Số người chết và bị thương|Số người bị thương",
    "thuong_nang": "Số người chết và bị thương|Số người thương nặng",
    "nhom_pt": "Phương tiện liên quan - PT1|Nhóm PT", "hinh_thuc": "Hình thức va chạm|Hình thức",
    "dang_duong": "Hiện trạng đường|Dạng đường", "mat_duong": "Hiện trạng đường|Loại mặt đường",
    "mat_do": "Mật độ giao thông", "thoi_tiet": "Tình trạng thời tiết", "phan_loai": "Phân loại tai nạn",
    "loi_vi_pham": "Lỗi vi phạm", "nguyen_nhan": "Nguyên nhân",
}


def doc_mot_file(duong_dan):
    """Đọc sheet 'DSTN' của 1 file Excel. Chỉ đọc các cột cần dùng cho nhanh.
    (Sheet TPHCM và QL1 trong file 2021 là tập con của DSTN - đã kiểm tra trùng 100% - nên bỏ qua.)"""
    # Đọc vài dòng đầu (không coi dòng nào là tiêu đề) để tìm vị trí dòng tiêu đề
    dau = pd.read_excel(duong_dan, sheet_name="DSTN", header=None, nrows=8)
    dong_stt = dau.index[dau[0].astype(str).str.strip() == "STT"][0]   # dòng có chữ 'STT' = dòng tiêu đề nhóm
    # Tiêu đề Excel gồm 2 dòng: dòng nhóm (gộp ô) + dòng cột con. Ghép lại thành "nhóm|con"
    ten_cot, nhom = [], None
    for i in range(dau.shape[1]):
        a, b = dau.iloc[dong_stt, i], dau.iloc[dong_stt + 1, i]
        if pd.notna(a):
            nhom = str(a).strip()                       # ô gộp: các cột con kế tiếp dùng chung nhóm này
        ten_cot.append(f"{nhom}|{str(b).strip()}" if pd.notna(b) else nhom)
    # Tìm vị trí (số thứ tự cột) của từng cột cần lấy; nếu file không có cột đó thì bỏ qua
    vi_tri = {}
    for ten_ngan, tieu_de in CAC_COT_CAN.items():
        if tieu_de in ten_cot:
            vi_tri[ten_ngan] = ten_cot.index(tieu_de)   # lấy cột xuất hiện đầu tiên
    thu_tu = sorted(vi_tri.items(), key=lambda x: x[1]) # sắp xếp theo vị trí cột trong file
    # Đọc dữ liệu thật: bỏ qua phần tiêu đề, chỉ lấy các cột đã chọn
    df = pd.read_excel(duong_dan, sheet_name="DSTN", header=None, skiprows=dong_stt + 2,
                       usecols=[v for _, v in thu_tu])
    df.columns = [k for k, _ in thu_tu]                 # đặt lại tên cột ngắn gọn
    for ten_ngan in CAC_COT_CAN:                        # cột nào file không có -> tạo cột rỗng
        if ten_ngan not in df.columns:
            df[ten_ngan] = pd.NA
    return df[list(CAC_COT_CAN)]                        # sắp xếp cột theo thứ tự thống nhất


def extract(thu_muc=THU_MUC_RAW):
    """BƯỚC 1: đọc tất cả file .xlsx trong data/raw rồi ghép thành 1 bảng.
    Trả về (bảng_gộp, danh_sách_thống_kê_từng_file)."""
    cac_bang, thong_ke = [], []
    for f in sorted(Path(thu_muc).glob("*.xlsx")):      # duyệt từng file xlsx
        df = doc_mot_file(f)                            # đọc 1 file
        df["nguon"] = f.stem                            # ghi nhớ vụ này đến từ file nào
        cac_bang.append(df)
        thong_ke.append({"file": f.name, "so_dong": len(df),
                         "so_cot_co_du_lieu": int(df.drop(columns="nguon").notna().any().sum())})
    return pd.concat(cac_bang, ignore_index=True), thong_ke   # ghép dọc 3 bảng


# =====================================================================
# B2. CLEAN - LÀM SẠCH
# =====================================================================
COT_CHU = ["tinh", "quan_huyen", "loai_duong", "dia_diem", "nhom_pt", "hinh_thuc", "dang_duong",
           "mat_duong", "mat_do", "thoi_tiet", "phan_loai", "loi_vi_pham", "nguyen_nhan"]
COT_SO = ["chet", "bi_thuong", "thuong_nang"]


def clean(df):
    """BƯỚC 2: làm sạch. Trả về (bảng_sạch, nhật_ký) - nhật ký ghi số dòng sau mỗi bước."""
    df = df.copy()                                      # làm việc trên bản sao, không sửa dữ liệu gốc
    nhat_ky = [("Dữ liệu đọc vào", len(df), "")]

    # --- 2.1 Chuẩn hóa văn bản: Unicode NFC, bỏ khoảng trắng thừa, ô rỗng -> thiếu ---
    for c in COT_CHU:
        s = df[c].astype("string")                      # kiểu chữ có hỗ trợ giá trị thiếu
        s = s.map(lambda x: unicodedata.normalize("NFC", x) if pd.notna(x) else x)  # gộp ký tự tiếng Việt về 1 dạng
        s = s.str.replace(r"\s+", " ", regex=True).str.strip()   # nhiều khoảng trắng -> 1, cắt hai đầu
        df[c] = s.replace("", pd.NA)                    # chuỗi rỗng coi như thiếu
    nhat_ky.append(("Chuẩn hóa văn bản", len(df), "NFC, bỏ khoảng trắng thừa"))

    # --- 2.2 Sửa kiểu dữ liệu: ngày, giờ, số ---
    ngay = pd.to_datetime(df["ngay"], format="%d/%m/%Y", errors="coerce")        # thử định dạng dd/mm/yyyy
    ngay = ngay.fillna(pd.to_datetime(df["ngay"], errors="coerce", dayfirst=True))  # ô nào lỗi thì thử cách khác
    df["ngay"] = ngay
    # giờ: chuyển về chữ 'hh:mm:ss' rồi lấy phần giờ (0-23)
    df["gio"] = pd.to_datetime(df["gio"].astype(str), format="%H:%M:%S", errors="coerce").dt.hour
    for c in COT_SO:                                    # số người chết/bị thương: chữ -> số, thiếu -> 0
        df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0).astype(int)
    nhat_ky.append(("Sửa kiểu dữ liệu", len(df), "ngày, giờ, số người"))

    # --- 2.3 Bỏ dòng thiếu thông tin bắt buộc (không có ngày, giờ hoặc tỉnh) ---
    truoc = len(df)
    df = df.dropna(subset=["ngay", "gio", "tinh"])
    nhat_ky.append(("Bỏ dòng thiếu ngày/giờ/tỉnh", len(df), f"bỏ {truoc - len(df)} dòng"))

    # --- 2.4 Bỏ dòng trùng (cùng thời điểm, địa điểm, hậu quả) ---
    truoc = len(df)
    khoa = ["ngay", "gio", "tinh", "quan_huyen", "dia_diem", "chet", "bi_thuong"]
    df = df.drop_duplicates(subset=khoa).reset_index(drop=True)
    nhat_ky.append(("Bỏ dòng trùng", len(df), f"bỏ {truoc - len(df)} dòng"))

    # --- 2.5 Gộp 2 cột lỗi: ưu tiên 'Lỗi vi phạm', thiếu thì lấy 'Nguyên nhân' ---
    df["loi_goc"] = df["loi_vi_pham"].fillna(df["nguyen_nhan"])
    df = df.drop(columns=["loi_vi_pham", "nguyen_nhan"])

    # --- 2.6 Giá trị thiếu còn lại -> 'Không rõ' (không bỏ dòng để giữ số vụ) ---
    for c in [c for c in COT_CHU if c in df.columns]:
        df[c] = df[c].fillna("Không rõ")
    df["loi_goc"] = df["loi_goc"].fillna("Không rõ")
    nhat_ky.append(("Điền 'Không rõ' cho ô thiếu", len(df), ""))
    return df, nhat_ky


# =====================================================================
# B3. TRANSFORM - BIẾN ĐỔI / CHUẨN HÓA / GOM NHÓM
# =====================================================================
# Bảng tra: tỉnh -> vùng miền (Bắc / Trung / Nam)
VUNG = {}
for _vung, _ds in {
    "Bắc": "Hà Nội,Hải Phòng,Quảng Ninh,Hải Dương,Hưng Yên,Thái Bình,Hà Nam,Nam Định,Ninh Bình,Vĩnh Phúc,"
           "Bắc Ninh,Bắc Giang,Phú Thọ,Thái Nguyên,Bắc Kạn,Cao Bằng,Lạng Sơn,Tuyên Quang,Hà Giang,Yên Bái,"
           "Lào Cai,Lai Châu,Điện Biên,Sơn La,Hòa Bình",
    "Trung": "Thanh Hóa,Nghệ An,Hà Tĩnh,Quảng Bình,Quảng Trị,Thừa Thiên Huế,Đà Nẵng,Quảng Nam,Quảng Ngãi,"
             "Bình Định,Phú Yên,Khánh Hòa,Ninh Thuận,Bình Thuận,Kon Tum,Gia Lai,Đắk Lắk,Đắk Nông,Lâm Đồng",
    "Nam": "Hồ Chí Minh,Bình Dương,Bình Phước,Tây Ninh,Đồng Nai,Bà Rịa - Vũng Tàu,Long An,Tiền Giang,Bến Tre,"
           "Trà Vinh,Vĩnh Long,Đồng Tháp,An Giang,Kiên Giang,Cần Thơ,Hậu Giang,Sóc Trăng,Bạc Liêu,Cà Mau",
}.items():
    for _t in _ds.split(","):
        VUNG[_t] = _vung

# Bảng tra: từ khóa trong "lỗi vi phạm" -> nhóm lỗi. Duyệt từ trên xuống, khớp từ khóa đầu tiên thì dừng.
NHOM_LOI = [
    ("nồng độ cồn", "Rượu bia"), ("rượu", "Rượu bia"),
    ("không đúng chiều", "Đi sai làn/chiều"), ("sai làn", "Đi sai làn/chiều"),
    ("chú ý", "Thiếu quan sát"), ("chuyển hướng", "Chuyển hướng sai"),
    ("khoảng cách", "Không giữ khoảng cách"), ("tốc độ", "Quá tốc độ"),
    ("vượt", "Vượt sai quy định"), ("nhường đường", "Không nhường đường"),
    ("qua đường", "Qua đường sai"), ("báo hiệu", "Không chấp hành báo hiệu"),
    ("thao tác", "Thao tác lái sai"),
]
THU = ["Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7", "Chủ nhật"]


def _nhom_loi(x):
    """Gom ~270 cách viết lỗi thành ~12 nhóm."""
    if x == "Không rõ":
        return "Không rõ"
    x = x.lower()                                       # so khớp không phân biệt hoa thường
    for tu_khoa, nhom in NHOM_LOI:
        if tu_khoa in x:
            return nhom
    return "Khác"


def _nhom_duong(x):
    """Gom 16 loại đường thành 5 nhóm."""
    x = x.lower()
    for tu_khoa, nhom in [("cao tốc", "Cao tốc"), ("quốc lộ", "Quốc lộ"), ("tỉnh", "Đường tỉnh"),
                          ("huyện", "Đường huyện/xã"), ("xã", "Đường huyện/xã")]:
        if tu_khoa in x:
            return nhom
    return "Không rõ" if x == "không rõ" else "Khác"


def _nhom_thoi_tiet(x):
    """Gom thời tiết: mưa/bão/lũ (kể cả 'đêm tối, mưa gió') về chung 1 nhóm."""
    x = x.lower()
    if "mưa" in x or "bão" in x or "lũ" in x:
        return "Mưa/bão"
    return x.capitalize()                               # 'Nắng', 'Râm', 'Đêm tối', 'Sương mù', 'Không rõ'


def transform(df):
    """BƯỚC 3: tạo các cột mới phục vụ phân tích. Trả về bảng đã biến đổi."""
    df = df.copy()
    # --- Thời gian ---
    df["date_key"] = df["ngay"].dt.strftime("%Y%m%d").astype(int)   # khóa ngày dạng 20201214
    df["thang"] = df["ngay"].dt.month                   # tháng 1-12
    df["quy"] = df["ngay"].dt.quarter                   # quý 1-4
    df["nam"] = df["ngay"].dt.year                      # năm
    df["thu"] = df["ngay"].dt.day_of_week.map(lambda i: THU[i])        # thứ trong tuần
    df["cuoi_tuan"] = np.where(df["ngay"].dt.day_of_week >= 5, "Cuối tuần", "Ngày thường")
    # --- Giờ: chia 5 khung (cut: khoảng [0,6) [6,11) ... ) ---
    df["khung_gio"] = pd.cut(df["gio"], bins=[-1, 5, 10, 13, 17, 23],
                             labels=["Đêm (0-5h)", "Sáng (6-10h)", "Trưa (11-13h)",
                                     "Chiều (14-17h)", "Tối (18-23h)"]).astype(str)
    df["ban_dem"] = np.where((df["gio"] >= 18) | (df["gio"] <= 5), "Ban đêm", "Ban ngày")
    # --- Địa điểm ---
    df["vung"] = df["tinh"].map(VUNG).fillna("Không rõ")             # tra bảng vùng miền
    df["nhom_duong"] = df["loai_duong"].map(_nhom_duong)             # gom loại đường
    df["noi_thi"] = np.where(df["loai_duong"].str.lower().str.contains("nội thị"), "Nội thị", "Ngoài nội thị")
    # --- Nguyên nhân, thời tiết ---
    df["nhom_loi"] = df["loi_goc"].map(_nhom_loi)
    df["nhom_thoi_tiet"] = df["thoi_tiet"].map(_nhom_thoi_tiet)
    # --- Mức độ nghiêm trọng, tính từ số người chết (theo đúng quy ước của cột 'Phân loại tai nạn':
    #     0 chết = Nhẹ, 1 chết = Nghiêm trọng, từ 2 chết = Rất nghiêm trọng+) ---
    df["muc_do3"] = np.select([df["chet"] == 0, df["chet"] == 1], ["Nhẹ", "Nghiêm trọng"], "Rất nghiêm trọng+")
    df["muc_do2"] = np.where(df["chet"] == 0, "Nhẹ", "Nghiêm trọng+")   # bản 2 mức dùng cho Decision Tree
    return df


# =====================================================================
# B4. LOAD - NẠP VÀO KHO
# =====================================================================

def nap_staging(engine, df_raw):
    """Lưu dữ liệu đã đọc (chưa làm sạch) vào stg.TaiNan_Raw để có bản lưu vết."""
    d = df_raw.astype(object).where(df_raw.notna(), None)            # NaN -> None (NULL trong SQL)
    d = d.astype({c: str for c in d.columns}).replace("None", None)  # mọi cột lưu dạng chữ
    d.to_sql("TaiNan_Raw", engine, schema="stg", if_exists="replace", index=False,
             dtype={c: sa.Unicode(500) for c in d.columns}, chunksize=2000)


def load(engine, df):
    """BƯỚC 4: nạp bảng chiều trước, rồi nạp bảng fact. Trả về số dòng mỗi bảng."""
    so_dong = {}
    df = df.copy()
    with engine.begin() as conn:                        # begin(): lỗi giữa chừng thì hoàn tác toàn bộ
        xoa_kho(conn)                                   # xóa dữ liệu cũ để nạp lại
        for ten, (khoa, cot_khoa, cot) in CHIEU.items():
            bang = md.tables[f"dw.{ten}"]
            cot_df = [c_df for _, c_df, _ in cot]       # tên cột tương ứng trong DataFrame
            if cot_khoa:                                # --- chiều có khóa tự nhiên (ngày, giờ) ---
                u = df[[cot_khoa] + cot_df].drop_duplicates(subset=cot_khoa).copy()
                if "ngay" in u:
                    u["ngay"] = u["ngay"].dt.date       # Timestamp -> date cho cột kiểu Date
                u = u.rename(columns={cot_khoa: khoa, **{c_df: c_db for c_db, c_df, _ in cot}})
                conn.execute(bang.insert(), u.to_dict("records"))
            else:                                       # --- chiều có khóa tự tăng ---
                u = df[cot_df].drop_duplicates()        # mỗi tổ hợp giá trị khác nhau = 1 dòng chiều
                ghi = u.rename(columns={c_df: c_db for c_db, c_df, _ in cot})
                conn.execute(bang.insert(), ghi.to_dict("records"))   # ghi vào bảng chiều
                tra = pd.read_sql(sa.select(bang), conn)              # đọc lại để lấy khóa SQL Server vừa tạo
                tra = tra.rename(columns={c_db: c_df for c_db, c_df, _ in cot})
                df = df.merge(tra, on=cot_df, how="left")             # gắn khóa vào từng vụ tai nạn
            so_dong[ten] = len(u)
        # --- Bảng fact: mỗi vụ = 1 dòng gồm các khóa + số liệu ---
        fact = pd.DataFrame({
            "DateKey": df["date_key"], "GioKey": df["gio"],
            **{khoa: df[khoa] for ten, (khoa, ck, _) in CHIEU.items() if ck is None},
            "SoNguoiChet": df["chet"], "SoNguoiBiThuong": df["bi_thuong"],
            "SoThuongNang": df["thuong_nang"], "SoVu": 1, "NguonFile": df["nguon"]})
        fact.to_sql("FactTaiNan", conn, schema="dw", if_exists="append", index=False, chunksize=5000)
        so_dong["FactTaiNan"] = len(fact)
    return so_dong


# =====================================================================
# C. ĐỌC DỮ LIỆU TỪ KHO
# =====================================================================

def doc_kho(engine):
    """Đọc bảng phẳng (fact + các chiều) từ SQL Server về DataFrame."""
    return pd.read_sql(sa.text(FLAT_SQL), engine, parse_dates=["ngay"])


def chay_het():
    """Chạy cả quy trình: python -m etl.etl"""
    engine = tao_database()
    raw, tk = extract()
    nap_staging(engine, raw)
    sach, _ = clean(raw)
    kq = transform(sach)
    THU_MUC_PROCESSED.mkdir(parents=True, exist_ok=True)
    kq.to_csv(THU_MUC_PROCESSED / "tai_nan_da_xu_ly.csv", index=False, encoding="utf-8-sig")
    print(load(engine, kq))


if __name__ == "__main__":
    chay_het()
