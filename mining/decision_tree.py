# -*- coding: utf-8 -*-
"""
mining/decision_tree.py  -  CÂY QUYẾT ĐỊNH: PHÂN LỚP MỨC ĐỘ NGHIÊM TRỌNG
=====================================================================
Mục tiêu: tìm các YẾU TỐ làm vụ tai nạn nghiêm trọng (có người chết), rút ra dưới dạng luật
"NẾU ... THÌ ...". Không dùng để dự đoán vụ đã xảy ra.

Vì sao vẫn cần kiểm định chéo (cross-validation)?
  Cây có thể "học thuộc" dữ liệu. Kiểm định chéo chia dữ liệu làm k phần, lần lượt học trên k-1 phần
  và chấm điểm trên phần còn lại -> cho biết luật rút ra có còn đúng với vụ cây chưa từng thấy không.
  Độ chính xác ở đây = độ tin cậy của luật.
"""
import pandas as pd
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, recall_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict, cross_validate
from sklearn.tree import DecisionTreeClassifier

from etl.etl import ghi_run, md


def tao_cay(max_depth, min_leaf):
    """Tạo cây quyết định với 2 tham số chống học thuộc."""
    return DecisionTreeClassifier(
        criterion="gini",            # đo độ "lẫn lộn" của 1 nút; cây chọn cách chia làm Gini giảm nhiều nhất
        max_depth=max_depth,         # độ sâu tối đa (số điều kiện tối đa trong 1 luật)
        min_samples_leaf=min_leaf,   # mỗi lá phải có ít nhất ngần này vụ -> luật có đủ bằng chứng
        random_state=42)             # cố định ngẫu nhiên để chạy lại ra cùng kết quả


def _kfold(so_fold):
    """Chia k phần, giữ tỷ lệ Nhẹ/Nghiêm trọng như nhau ở mọi phần (stratified)."""
    return StratifiedKFold(n_splits=so_fold, shuffle=True, random_state=42)


def chon_do_sau(X, y, cac_do_sau=(2, 3, 4, 5, 6, 8), min_leaf=50, so_fold=5):
    """Thử nhiều độ sâu, đo độ chính xác bằng kiểm định chéo -> chọn độ sâu hợp lý."""
    dong = []
    for d in cac_do_sau:
        kq = cross_validate(tao_cay(d, min_leaf), X, y, cv=_kfold(so_fold),
                            scoring=["accuracy", "f1"], return_train_score=True)
        dong.append({"Độ sâu": d,
                     "Accuracy (huấn luyện)": kq["train_accuracy"].mean(),   # điểm trên dữ liệu đã học
                     "Accuracy (kiểm định)": kq["test_accuracy"].mean(),     # điểm trên dữ liệu chưa thấy
                     "F1 lớp nghiêm trọng": kq["test_f1"].mean()})
    # Nếu điểm huấn luyện cao hơn hẳn điểm kiểm định => cây đang học thuộc (overfitting)
    return pd.DataFrame(dong)


def danh_gia(X, y, max_depth, min_leaf, so_fold=5):
    """Đánh giá cây đã chọn bằng kiểm định chéo: mỗi vụ được dự đoán bởi cây KHÔNG học vụ đó."""
    du_doan = cross_val_predict(tao_cay(max_depth, min_leaf), X, y, cv=_kfold(so_fold))
    return {
        "accuracy": accuracy_score(y, du_doan),
        "baseline": max(y.mean(), 1 - y.mean()),     # đoán toàn bộ là lớp đông nhất thì được bao nhiêu
        "f1_nghiem_trong": f1_score(y, du_doan),
        "recall_nghiem_trong": recall_score(y, du_doan),   # bắt được bao nhiêu % vụ nghiêm trọng
        # ma trận nhầm lẫn: hàng = thực tế, cột = dự đoán
        "ma_tran": pd.DataFrame(confusion_matrix(y, du_doan),
                                index=["Thực tế: Nhẹ", "Thực tế: Nghiêm trọng+"],
                                columns=["Dự đoán: Nhẹ", "Dự đoán: Nghiêm trọng+"]),
    }


def huan_luyen(X, y, max_depth, min_leaf):
    """Huấn luyện cây cuối cùng trên TOÀN BỘ dữ liệu để rút luật."""
    return tao_cay(max_depth, min_leaf).fit(X, y)


def do_quan_trong(cay, X, top=10):
    """Mức đóng góp của từng thuộc tính vào việc phân chia (tổng = 1)."""
    s = pd.Series(cay.feature_importances_, index=X.columns)
    return s[s > 0].sort_values(ascending=False).head(top)


def trich_luat(cay, X, y):
    """Đi từ gốc tới từng lá, ghi lại các điều kiện -> mỗi lá là 1 luật."""
    t = cay.tree_                                   # cấu trúc bên trong của cây
    ten = list(X.columns)
    la_cua_vu = cay.apply(X)                        # mỗi vụ rơi vào lá nào
    luat = []

    def di(nut, dieu_kien):
        if t.children_left[nut] == -1:              # -1 = không có con -> đây là lá
            vu = la_cua_vu == nut                   # các vụ thuộc lá này
            luat.append({"Luật": _viet_luat(dieu_kien),
                         "Số vụ": int(vu.sum()),
                         "Tỷ lệ nghiêm trọng (%)": round(100 * y[vu].mean(), 1),
                         "Kết luận": "Nghiêm trọng+" if y[vu].mean() >= 0.5 else "Nhẹ"})
            return
        cot = ten[t.feature[nut]]                   # thuộc tính dùng để chia ở nút này, vd 'Loại đường = Quốc lộ'
        # cột one-hot chỉ có 0/1, ngưỡng 0.5: nhánh trái (<=0.5) là "KHÔNG phải", nhánh phải là "đúng là"
        di(t.children_left[nut], dieu_kien + [(cot, False)])
        di(t.children_right[nut], dieu_kien + [(cot, True)])

    di(0, [])                                       # bắt đầu từ nút gốc (số 0)
    return pd.DataFrame(luat).sort_values("Tỷ lệ nghiêm trọng (%)", ascending=False).reset_index(drop=True)


def _viet_luat(dieu_kien):
    """Đổi danh sách điều kiện thành câu dễ đọc.
    Nếu đã biết 'Loại đường = Quốc lộ' thì bỏ các điều kiện thừa kiểu 'Loại đường ≠ Đường tỉnh'."""
    da_biet = {c.split(" = ")[0] for c, dung in dieu_kien if dung}   # thuộc tính đã xác định giá trị
    phan = []
    for cot, dung in dieu_kien:
        thuoc_tinh = cot.split(" = ")[0]
        if dung:
            phan.append(cot)                                  # 'Loại đường = Quốc lộ'
        elif thuoc_tinh not in da_biet:
            phan.append(cot.replace(" = ", " ≠ "))            # 'Phương tiện ≠ Ô tô con'
    return "NẾU " + " VÀ ".join(phan) if phan else "(mọi vụ)"


def ve_cay(cay, X, do_sau_hien_thi=3):
    """Vẽ cây (chỉ vài tầng đầu cho dễ nhìn). Trả về hình matplotlib."""
    import matplotlib.pyplot as plt
    from sklearn.tree import plot_tree
    fig, ax = plt.subplots(figsize=(22, 9))
    plot_tree(cay, feature_names=list(X.columns), class_names=["Nhẹ", "Nghiêm trọng+"],
              max_depth=do_sau_hien_thi,    # số tầng hiển thị
              filled=True,                  # tô màu theo lớp chiếm đa số
              proportion=True,              # hiện tỷ lệ % thay vì số vụ
              impurity=False, rounded=True, fontsize=9, ax=ax)
    return fig


def luu(engine, tham_so, ket_qua, bang_luat):
    """Lưu 1 lần chạy + các luật vào schema mining."""
    run_id = ghi_run(engine, "Decision Tree", tham_so, ket_qua)
    d = bang_luat.rename(columns={"Luật": "Luat", "Số vụ": "SoVu", "Tỷ lệ nghiêm trọng (%)": "TyLeNghiemTrong"})
    d = d[["Luat", "SoVu", "TyLeNghiemTrong"]].assign(RunID=run_id)
    with engine.begin() as conn:
        conn.execute(md.tables["mining.TreeRule"].insert(), d.to_dict("records"))
    return run_id
