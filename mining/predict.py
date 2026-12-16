# -*- coding: utf-8 -*-
"""
mining/predict.py  -  HỆ DỰ ĐOÁN NGUY CƠ TAI NẠN CÓ NGƯỜI CHẾT
=====================================================================
Câu hỏi: với hoàn cảnh này, NẾU tai nạn xảy ra thì khả năng có người chết là bao nhiêu?
Hệ KHÔNG dự đoán tai nạn có xảy ra hay không (kho chỉ có các vụ đã xảy ra).

Thuật toán (chỉ dùng thuật toán của đề tài):
  - Decision Tree : tính xác suất (tỷ lệ vụ có người chết trong lá) và giải thích bằng điều kiện của lá.
  - K-Means       : xếp hoàn cảnh vào nhóm vụ tương tự, CHỈ dùng hoàn cảnh (không dùng số chết/bị thương).
"Lỗi thường gặp" chỉ là đếm, không phải dự đoán.
"""
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import (accuracy_score, confusion_matrix, f1_score, recall_score, roc_auc_score,
                             silhouette_score)
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

# Thuộc tính đầu vào: đều là thông tin biết sớm (không cần điều tra như 'lỗi', 'va chạm')
COT_CHU = ["tinh", "loai_duong", "nhom_pt", "nhom_thoi_tiet", "dang_duong", "mat_duong"]
COT_SO = ["gio", "thang"]
TEN = {"tinh": "Tỉnh", "loai_duong": "Loại đường", "nhom_pt": "Phương tiện", "nhom_thoi_tiet": "Thời tiết",
       "dang_duong": "Dạng đường", "mat_duong": "Mặt đường", "gio": "Giờ", "thang": "Tháng"}

# Tham số chọn bằng kiểm định chéo trên 80% vụ đầu (tiêu chí AUC)
MIN_LA = 50          # mỗi lá ít nhất 50 vụ; không giới hạn độ sâu
TY_LE_HOC = 0.8      # 80% vụ đầu để học, 20% vụ sau để kiểm tra
NGUONG_THAP, NGUONG_CAO = 35, 55     # mức nguy cơ (%), do nhóm đề tài quy ước


# ---------------------------------------------------------------- Decision Tree
def _ma_hoa(df, cot_chu, cot=None):
    """One-hot các cột chữ, giữ nguyên giờ và tháng. cot: danh sách cột lúc huấn luyện."""
    X = pd.concat([pd.get_dummies(df[cot_chu], prefix_sep="=").astype(int), df[COT_SO].astype(int)], axis=1)
    return X if cot is None else X.reindex(columns=cot, fill_value=0)


def _tao_cay():
    return DecisionTreeClassifier(criterion="gini", min_samples_leaf=MIN_LA, random_state=42)


def huan_luyen(df, dung_tinh=True):
    """df: bảng phẳng đã lọc (preprocess.loc_du_lieu). Trả về mô hình + kết quả đánh giá theo thời gian."""
    df = df.sort_values(["ngay", "tai_nan_key"]).reset_index(drop=True)
    cot_chu = [c for c in COT_CHU if dung_tinh or c != "tinh"]
    y = (df["chet"] > 0).astype(int)

    # 1. Đánh giá: học trên quá khứ, chấm trên các vụ xảy ra sau
    X = _ma_hoa(df, cot_chu)
    cat = int(len(df) * TY_LE_HOC)
    p = _tao_cay().fit(X[:cat], y[:cat]).predict_proba(X[cat:])[:, 1]
    that = y[cat:]
    nhom = pd.qcut(p, 5, duplicates="drop")          # chia 5 nhóm để xem xác suất có sát thực tế không
    sat = pd.DataFrame({"du_doan": p, "thuc_te": that.values}).groupby(nhom, observed=True).mean()
    danh_gia = {
        "auc": roc_auc_score(that, p),
        "accuracy": accuracy_score(that, p >= .5),
        "baseline": max(that.mean(), 1 - that.mean()),
        "recall": recall_score(that, p >= .5),
        "f1": f1_score(that, p >= .5),
        "ma_tran": pd.DataFrame(confusion_matrix(that, p >= .5),
                                index=["Thực tế: Nhẹ", "Thực tế: Có người chết"],
                                columns=["Dự đoán: Nhẹ", "Dự đoán: Có người chết"]),
        "do_sat": sat.reset_index(drop=True),
        "tu_ngay": df["ngay"].iloc[cat], "so_vu_kiem_tra": len(df) - cat,
    }

    # 2. Mô hình dùng để dự đoán: học trên toàn bộ dữ liệu
    return {"cay": _tao_cay().fit(X, y), "cot": list(X.columns), "cot_chu": cot_chu, "danh_gia": danh_gia}


def du_doan(mo_hinh, ho_so):
    """ho_so: dict {tên cột: giá trị}. Trả về xác suất (%), số vụ trong lá, yếu tố tác động, điều kiện."""
    cay, cot = mo_hinh["cay"], mo_hinh["cot"]
    x = _ma_hoa(pd.DataFrame([ho_so]), mo_hinh["cot_chu"], cot)
    t = cay.tree_
    duong = cay.decision_path(x).indices              # các nút đi qua, từ gốc tới lá
    gia_tri = t.value[:, 0, :]
    ty_le = 100 * gia_tri[:, 1] / gia_tri.sum(axis=1)  # % vụ có người chết tại mỗi nút

    # Mỗi lần rẽ nhánh làm tỷ lệ tăng/giảm: cộng phần thay đổi đó cho thuộc tính dùng để rẽ
    tac_dong, dieu_kien = {}, {}
    for cha, con in zip(duong[:-1], duong[1:]):
        ten_cot = cot[t.feature[cha]]
        goc, _, gt = ten_cot.partition("=")
        tac_dong[goc] = tac_dong.get(goc, 0) + ty_le[con] - ty_le[cha]
        sang_phai = con == t.children_right[cha]
        d = dieu_kien.setdefault(goc, {"la": None, "khong": [], "tu": None, "den": None})
        if goc in COT_SO:
            nguong = t.threshold[cha]
            if sang_phai:
                d["tu"] = int(np.floor(nguong)) + 1
            else:
                d["den"] = int(np.floor(nguong))
        elif sang_phai:
            d["la"] = gt
        else:
            d["khong"].append(gt)

    la = duong[-1]
    return {"xac_suat": float(ty_le[la]), "muc_chung": float(ty_le[0]), "so_vu": int(t.n_node_samples[la]),
            "tac_dong": pd.Series({TEN[k]: v for k, v in tac_dong.items()}, dtype=float)
                          .sort_values(key=abs, ascending=False),
            "dieu_kien": [_viet(k, d) for k, d in dieu_kien.items()]}


def _viet(cot, d):
    """Gộp các điều kiện cùng thuộc tính thành 1 câu ngắn."""
    ten = TEN[cot]
    if cot in COT_SO:
        if d["tu"] is not None and d["den"] is not None:
            return f"{ten} {d['tu']}" if d["tu"] == d["den"] else f"{ten} từ {d['tu']} đến {d['den']}"
        return f"{ten} từ {d['tu']}" if d["tu"] is not None else f"{ten} đến {d['den']}"
    if d["la"] is not None:
        return f"{ten} = {d['la']}"
    them = f" và {len(d['khong']) - 3} giá trị khác" if len(d["khong"]) > 3 else ""
    return f"{ten} không phải {', '.join(d['khong'][:3])}{them}"


def muc_nguy_co(xac_suat):
    return "Thấp" if xac_suat < NGUONG_THAP else "Cao" if xac_suat > NGUONG_CAO else "Trung bình"


# ---------------------------------------------------------------- K-Means
XE_LON = ["Ô tô tải", "Ô tô khách", "Rơ mooc, Sơ mi rơ mooc"]


def _dac_trung(df):
    """Đặc trưng CHỈ gồm hoàn cảnh, để xếp được một trường hợp chưa xảy ra vào cụm."""
    duong = df["loai_duong"].str.lower()
    return pd.DataFrame({
        "Cao tốc": duong.str.contains("cao tốc"), "Quốc lộ": duong.str.contains("quốc lộ"),
        "Đường tỉnh": duong.str.contains("tỉnh"), "Đường huyện/xã": duong.str.contains("huyện|xã"),
        "Nội thị": duong.str.contains("nội thị"),
        "Mô tô": df["nhom_pt"] == "Mô tô, xe máy", "Ô tô con": df["nhom_pt"] == "Ô tô con",
        "Xe tải/khách": df["nhom_pt"].isin(XE_LON), "Mưa/bão": df["nhom_thoi_tiet"] == "Mưa/bão",
        "Giờ (sin)": np.sin(2 * np.pi * df["gio"].astype(int) / 24),
        "Giờ (cos)": np.cos(2 * np.pi * df["gio"].astype(int) / 24),
    }).astype(float)


def phan_nhom(df, cac_k=range(2, 9)):
    """Chọn k theo Silhouette (mẫu 5.000 vụ) rồi phân cụm toàn bộ."""
    scaler = StandardScaler()
    Z = scaler.fit_transform(_dac_trung(df))
    mau = np.random.RandomState(0).choice(len(Z), min(5000, len(Z)), replace=False)
    tot = None
    for k in cac_k:
        km = KMeans(n_clusters=k, n_init=10, random_state=42).fit(Z)
        diem = silhouette_score(Z[mau], km.labels_[mau])
        if tot is None or diem > tot[0]:
            tot = (diem, k, km)
    diem, k, km = tot
    d = df.assign(cum=km.labels_, co_chet=(df["chet"] > 0) * 100.0)
    ho_so = {}
    for c, g in d.groupby("cum"):
        xe, duong = g["nhom_pt"].mode()[0], g["loai_duong"].mode()[0]
        ho_so[int(c)] = {"so_vu": len(g), "co_chet": g["co_chet"].mean(),
                         "xe": xe, "ty_le_xe": 100 * (g["nhom_pt"] == xe).mean(),
                         "duong": duong, "ty_le_duong": 100 * (g["loai_duong"] == duong).mean(),
                         "ban_dem": 100 * (g["ban_dem"] == "Ban đêm").mean()}
    return {"km": km, "scaler": scaler, "k": k, "silhouette": diem, "ho_so": ho_so}


def tim_nhom(nhom, ho_so):
    """Cụm gần nhất của một hoàn cảnh."""
    Z = nhom["scaler"].transform(_dac_trung(pd.DataFrame([ho_so])))
    c = int(nhom["km"].predict(Z)[0])
    return c, nhom["ho_so"][c]


# ---------------------------------------------------------------- Lỗi thường gặp (đếm)
def loi_thuong_gap(df, nhom_duong, nhom_pt, khung_gio, toi_thieu=50, top=5):
    """Đếm lỗi trong các vụ cùng loại đường + phương tiện + khung giờ (ít vụ quá thì bỏ khung giờ)."""
    g = df[(df["nhom_duong"] == nhom_duong) & (df["nhom_pt"] == nhom_pt)]
    cung_gio = g[g["khung_gio"] == khung_gio]
    pham_vi = f"{nhom_duong}, {nhom_pt}"
    if (cung_gio["nhom_loi"] != "Không rõ").sum() >= toi_thieu:
        g, pham_vi = cung_gio, f"{pham_vi}, {khung_gio}"
    ro = g.loc[g["nhom_loi"] != "Không rõ", "nhom_loi"]
    return {"ty_le": (100 * ro.value_counts(normalize=True)).head(top), "so_vu": len(ro),
            "khong_ro": len(g) - len(ro), "pham_vi": pham_vi}
