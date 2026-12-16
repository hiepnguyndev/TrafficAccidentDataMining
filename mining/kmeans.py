# -*- coding: utf-8 -*-
"""
mining/kmeans.py  -  K-MEANS: PHÂN NHÓM CÁC VỤ TAI NẠN
=====================================================================
Ý tưởng K-Means:
  1. Chọn ngẫu nhiên k tâm cụm.
  2. Gán mỗi vụ vào tâm gần nhất (khoảng cách Euclid trên các đặc trưng đã chuẩn hóa).
  3. Tính lại tâm = trung bình các vụ trong cụm.
  4. Lặp bước 2-3 đến khi tâm không đổi.
Không cần nhãn, không chia train/test. Chọn k bằng 2 chỉ số:
  - SSE (inertia): tổng bình phương khoảng cách tới tâm, càng nhỏ càng chặt; tìm "khuỷu tay" (elbow).
  - Silhouette (-1..1): càng gần 1 thì các cụm càng tách biệt.
"""
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score

from etl.etl import ghi_run, md


def thu_nhieu_k(Z, cac_k=range(2, 9), co_mau=5000):
    """Chạy K-Means với nhiều k, trả về SSE và Silhouette để chọn k."""
    # Silhouette tính trên mẫu ngẫu nhiên 5.000 vụ cho nhanh (tính trên 25.000 vụ rất chậm)
    mau = np.random.RandomState(0).choice(len(Z), min(co_mau, len(Z)), replace=False)
    dong = []
    for k in cac_k:
        km = KMeans(n_clusters=k, n_init=10, random_state=42).fit(Z)   # n_init=10: chạy 10 lần, lấy lần tốt nhất
        dong.append({"k": k, "SSE (inertia)": km.inertia_,
                     "Silhouette": silhouette_score(Z[mau], km.labels_[mau])})
    return pd.DataFrame(dong)


def phan_cum(Z, k):
    """Chạy K-Means với k đã chọn, trả về nhãn cụm của từng vụ (0..k-1)."""
    km = KMeans(n_clusters=k, n_init=20, random_state=42).fit(Z)
    return km.labels_


def ho_so_cum(df, nhan):
    """Mô tả từng cụm: quy mô, hậu quả trung bình, đặc điểm nổi bật."""
    d = df.assign(cum=nhan)                                 # gắn số cụm vào từng vụ
    pt = lambda ten: (lambda s: 100 * (s == ten).mean())   # hàm tính % vụ có giá trị 'ten'
    hs = d.groupby("cum").agg(
        **{"Số vụ": ("chet", "size"),
           "Chết TB/vụ": ("chet", "mean"),
           "Bị thương TB/vụ": ("bi_thuong", "mean"),
           "% có người chết": ("muc_do2", pt("Nghiêm trọng+")),
           "% mô tô": ("nhom_pt", pt("Mô tô, xe máy")),
           "% ô tô con": ("nhom_pt", pt("Ô tô con")),
           "% quốc lộ": ("nhom_duong", pt("Quốc lộ")),
           "% ban đêm": ("ban_dem", pt("Ban đêm")),
           "% người với xe": ("hinh_thuc", pt("Người với xe")),
           "Giờ (trung vị)": ("gio", "median")})
    hs.insert(1, "Tỷ lệ (%)", 100 * hs["Số vụ"] / len(d))  # cụm chiếm bao nhiêu % tổng số vụ
    # Tự sinh câu mô tả ngắn cho từng cụm (phương tiện chính, loại đường chính, hậu quả)
    mo_ta = []
    for c, g in d.groupby("cum"):
        xe = g["nhom_pt"].value_counts(normalize=True)      # tỷ lệ từng loại xe trong cụm
        duong = g["nhom_duong"].value_counts(normalize=True)
        mo_ta.append(f"{xe.index[0]} ({xe.iloc[0]:.0%}), {duong.index[0]} ({duong.iloc[0]:.0%}), "
                     f"{100 * (g['ban_dem'] == 'Ban đêm').mean():.0f}% ban đêm, "
                     f"{100 * (g['muc_do2'] == 'Nghiêm trọng+').mean():.0f}% có người chết")
    hs["Mô tả"] = mo_ta
    return hs.round(2)


def luu(engine, k, ket_qua, df, nhan, ho_so):
    """Lưu lần chạy, cụm của từng vụ và hồ sơ cụm vào schema mining."""
    run_id = ghi_run(engine, "K-Means", {"k": k}, ket_qua)
    kq = pd.DataFrame({"RunID": run_id, "TaiNanKey": df["tai_nan_key"].astype(int), "ClusterID": nhan.astype(int)})
    hs = pd.DataFrame({"RunID": run_id, "ClusterID": ho_so.index.astype(int),
                       "SoVu": ho_so["Số vụ"].astype(int), "TyLe": ho_so["Tỷ lệ (%)"],
                       "ChetTrungBinh": ho_so["Chết TB/vụ"], "BiThuongTrungBinh": ho_so["Bị thương TB/vụ"],
                       "TyLeNghiemTrong": ho_so["% có người chết"], "MoTa": ho_so["Mô tả"]})
    with engine.begin() as conn:
        conn.execute(md.tables["mining.ClusterResult"].insert(), kq.to_dict("records"))
        conn.execute(md.tables["mining.ClusterProfile"].insert(), hs.to_dict("records"))
    return run_id
