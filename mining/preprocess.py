# -*- coding: utf-8 -*-
"""
mining/preprocess.py  -  TIỀN XỬ LÝ DÙNG CHUNG CHO 3 KỸ THUẬT KHAI PHÁ
=====================================================================
Dữ liệu đầu vào: bảng phẳng đọc từ kho (etl.doc_kho).
Ở đây chỉ biến đổi dữ liệu sang dạng thuật toán hiểu được:
  - Decision Tree : mã hóa one-hot (chữ -> các cột 0/1)
  - K-Means       : đặc trưng dạng số + chuẩn hóa thang đo
  - Apriori       : bảng "giao dịch" True/False
"""
import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler

# Tên hiển thị tiếng Việt cho từng cột (để luật/biểu đồ dễ đọc)
TEN_COT = {
    "khung_gio": "Khung giờ", "nhom_duong": "Loại đường", "noi_thi": "Khu vực",
    "nhom_pt": "Phương tiện", "hinh_thuc": "Va chạm", "nhom_thoi_tiet": "Thời tiết",
    "nhom_loi": "Lỗi", "cuoi_tuan": "Ngày", "vung": "Vùng", "ban_dem": "Thời điểm",
    "muc_do2": "Mức độ",
}

# Các thuộc tính mô tả hoàn cảnh vụ tai nạn (KHÔNG có số người chết/bị thương,
# vì mức độ nghiêm trọng được tính từ số người chết -> đưa vào sẽ thành "chép đáp án")
THUOC_TINH = ["khung_gio", "nhom_duong", "noi_thi", "nhom_pt", "hinh_thuc",
              "nhom_thoi_tiet", "nhom_loi", "cuoi_tuan"]

NHAN = "muc_do2"                 # cột nhãn cho Decision Tree
LOP_NANG = "Nghiêm trọng+"       # lớp quan tâm (có người chết)


def loc_du_lieu(df, chi_vu_du_thong_tin=True):
    """Chọn các vụ dùng để khai phá.
    File 8T2022 không có thông tin phương tiện, lỗi, thời tiết... nên mặc định bỏ
    các vụ không rõ phương tiện để thuật toán không học từ toàn ô 'Không rõ'."""
    if chi_vu_du_thong_tin:
        df = df[df["nhom_pt"] != "Không rõ"]           # giữ vụ có thông tin phương tiện
    return df.reset_index(drop=True)                   # đánh lại số thứ tự dòng 0..n-1


def ma_hoa_onehot(df, cot=THUOC_TINH):
    """Mã hóa one-hot cho Decision Tree.
    Ví dụ cột 'Loại đường' có 3 giá trị -> 3 cột: 'Loại đường = Quốc lộ', 'Loại đường = Đường tỉnh'...
    mỗi cột nhận 1 nếu vụ đó có giá trị này, ngược lại 0."""
    X = df[cot].rename(columns=TEN_COT)                # đổi tên cột sang tiếng Việt
    hai_gia_tri = [c for c in X.columns if X[c].nunique() == 2]   # vd 'Khu vực': Nội thị / Ngoài nội thị
    X = pd.get_dummies(X, prefix_sep=" = ")            # tạo các cột 0/1
    # Thuộc tính chỉ có 2 giá trị thì 1 cột là đủ (cột kia luôn ngược lại) -> bỏ cột thứ hai cho luật gọn
    for c in hai_gia_tri:
        X = X.drop(columns=[k for k in X.columns if k.startswith(c + " = ")][1:])
    return X.astype(int)


def nhan_phan_lop(df):
    """Nhãn y: 1 = Nghiêm trọng+ (có người chết), 0 = Nhẹ."""
    return (df[NHAN] == LOP_NANG).astype(int)


def dac_trung_kmeans(df):
    """Tạo 12 đặc trưng dạng số cho K-Means rồi chuẩn hóa.
    K-Means tính khoảng cách giữa các điểm nên mọi đặc trưng phải là số."""
    F = pd.DataFrame({
        # --- Hậu quả (cắt giá trị quá lớn để vài vụ đặc biệt không kéo lệch cả cụm) ---
        "Số người chết": df["chet"].clip(upper=5),
        "Số người bị thương": df["bi_thuong"].clip(upper=6),
        "Số thương nặng": df["thuong_nang"].clip(upper=4),
        # --- Hoàn cảnh: 1 = có, 0 = không ---
        "Quốc lộ": (df["nhom_duong"] == "Quốc lộ").astype(int),
        "Nội thị": (df["noi_thi"] == "Nội thị").astype(int),
        "Mô tô": (df["nhom_pt"] == "Mô tô, xe máy").astype(int),
        "Ô tô con": (df["nhom_pt"] == "Ô tô con").astype(int),
        "Xe tải/khách": df["nhom_pt"].isin(["Ô tô tải", "Ô tô khách", "Rơ mooc, Sơ mi rơ mooc"]).astype(int),
        "Người với xe": (df["hinh_thuc"] == "Người với xe").astype(int),
        "Ban đêm": (df["ban_dem"] == "Ban đêm").astype(int),
        # --- Giờ là đại lượng vòng tròn (23h sát 0h), nên biểu diễn bằng sin/cos thay vì số 0..23 ---
        "Giờ (sin)": np.sin(2 * np.pi * df["gio"] / 24),
        "Giờ (cos)": np.cos(2 * np.pi * df["gio"] / 24),
    })
    # Chuẩn hóa: đưa mọi đặc trưng về trung bình 0, độ lệch chuẩn 1,
    # để đặc trưng có giá trị lớn (số bị thương) không lấn át đặc trưng 0/1
    Z = StandardScaler().fit_transform(F)
    return F, Z


def tao_giao_dich(df, cot=THUOC_TINH + [NHAN]):
    """Chuyển mỗi vụ thành 1 'giỏ hàng' cho Apriori.
    Mỗi cột là 1 mục dạng 'Loại đường = Quốc lộ', giá trị True nếu vụ có mục đó.
    Các giá trị 'Không rõ' bị bỏ vì không mang thông tin."""
    d = df[cot].rename(columns=TEN_COT)
    gd = pd.get_dummies(d, prefix_sep=" = ").astype(bool)          # one-hot dạng True/False
    gd = gd[[c for c in gd.columns if not c.endswith("= Không rõ")]]  # bỏ mục 'Không rõ'
    return gd
