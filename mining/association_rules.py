# -*- coding: utf-8 -*-
"""
mining/association_rules.py  -  LUẬT KẾT HỢP (APRIORI) - PHẦN PHỤ
=====================================================================
Mỗi vụ = 1 "giỏ" các mục, vd {Loại đường = Quốc lộ, Phương tiện = Mô tô, Mức độ = Nghiêm trọng+}.
Apriori:
  1. Tìm các tập mục xuất hiện cùng nhau thường xuyên (support >= ngưỡng).
     Nguyên lý Apriori: tập con của tập không phổ biến cũng không phổ biến -> cắt bớt rất nhiều.
  2. Từ tập phổ biến sinh luật A => B.
Ba chỉ số:
  - Support    = tỷ lệ vụ có cả A và B
  - Confidence = trong các vụ có A, bao nhiêu % có B
  - Lift       = Confidence / tỷ lệ chung của B.  Lift > 1: A làm B xảy ra nhiều hơn bình thường.
"""
import pandas as pd
from mlxtend.frequent_patterns import apriori
from mlxtend.frequent_patterns import association_rules as sinh_luat

from etl.etl import ghi_run, md


def tim_luat(gd, min_support=0.03, min_confidence=0.5, min_lift=1.1, ve_phai=None, max_len=4):
    """gd: bảng giao dịch True/False (preprocess.tao_giao_dich).
    ve_phai: chỉ giữ luật có vế phải đúng bằng mục này (vd 'Mức độ = Nghiêm trọng+'); None = giữ tất cả."""
    # Bước 1: tìm tập mục phổ biến (tối đa max_len mục trong 1 tập)
    tap = apriori(gd, min_support=min_support, use_colnames=True, max_len=max_len)
    if tap.empty:
        return pd.DataFrame(columns=["Vế trái", "Vế phải", "Support", "Confidence", "Lift"]), 0
    # Bước 2: sinh luật, giữ luật có confidence >= ngưỡng
    luat = sinh_luat(tap, num_itemsets=len(gd), metric="confidence", min_threshold=min_confidence)
    luat = luat[luat["lift"] >= min_lift]               # bỏ luật không mạnh hơn ngẫu nhiên
    # Đổi tập mục (frozenset) thành chữ để dễ đọc
    noi = lambda s: " VÀ ".join(sorted(s))
    kq = pd.DataFrame({"Vế trái": luat["antecedents"].map(noi), "Vế phải": luat["consequents"].map(noi),
                       "Support": luat["support"], "Confidence": luat["confidence"], "Lift": luat["lift"]})
    if ve_phai:
        kq = kq[kq["Vế phải"] == ve_phai]               # chỉ giữ luật dẫn tới kết quả quan tâm
    return kq.sort_values("Lift", ascending=False).round(3).reset_index(drop=True), len(tap)


def luu(engine, tham_so, bang_luat):
    """Lưu lần chạy + các luật vào mining.AssociationRule."""
    run_id = ghi_run(engine, "Apriori", tham_so, f"{len(bang_luat)} luật")
    d = bang_luat.rename(columns={"Vế trái": "VeTrai", "Vế phải": "VePhai"}).assign(RunID=run_id)
    with engine.begin() as conn:
        conn.execute(md.tables["mining.AssociationRule"].insert(), d.to_dict("records"))
    return run_id
