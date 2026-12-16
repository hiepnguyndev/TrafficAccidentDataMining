from html import escape

import altair as alt
import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from etl import etl                                              # module xử lý dữ liệu + kho
from mining import association_rules as ar                       # luật kết hợp
from mining import decision_tree as dt                           # cây quyết định
from mining import kmeans as km                                  # phân cụm
from mining import predict as dd                                   # hệ dự đoán nguy cơ
from mining import preprocess as pp                              # tiền xử lý dùng chung

st.set_page_config(page_title="Phân tích tai nạn giao thông Việt Nam", page_icon="🚦", layout="wide")

KR = "Không rõ"
MUC_DO = ["Nhẹ", "Nghiêm trọng", "Rất nghiêm trọng+"]
KHUNG_GIO = ["Đêm (0-5h)", "Sáng (6-10h)", "Trưa (11-13h)", "Chiều (14-17h)", "Tối (18-23h)"]


# =====================================================================
# 1. GIAO DIỆN DÙNG CHUNG: màu, định dạng số, thẻ, biểu đồ
# =====================================================================
# ---- Màu ----
XANH = "#257de0"            # số lượng (số vụ, số người)
CAM = "#f47230"             # tỷ lệ vụ có người chết
CHU, CHU_PHU, LUOI = "#191919", "#666666", "#e7e7e7"
DAI_XANH = ["#eef5fd", "#9dc8f7", "#338ced", "#0f4a96"]   # thang đậm nhạt cho bảng nhiệt
PHONG = "Source Sans, Source Sans Pro, Segoe UI, sans-serif"

CSS = """
<style>
.block-container {padding-top: 3.2rem; max-width: 1400px;}
[data-testid="stMetric"] {background:#fff; padding:1.1rem 1.3rem;}
[data-testid="stMetricValue"] {font-weight:700;}
[class*="st-key-the_"] {background:#fff; padding:1.2rem 1.4rem;}
[data-testid="stSidebarNavLink"] span {font-size:1.08rem;}
[data-testid="stNavSectionHeader"] {font-size:1rem;}
.mo-ta {color:#555; font-size:1.05rem; margin:-.6rem 0 .6rem 0;}
.the-luat {background:#fff; border:1px solid #dfe4ea; border-left:5px solid #f47230; border-radius:10px;
           padding:1rem 1.3rem; margin-bottom:.8rem; display:flex; gap:1.4rem; align-items:center;}
.the-luat .so {font-size:1.9rem; font-weight:700; min-width:7.5rem; line-height:1.1;}
.the-luat .so small {display:block; font-size:.85rem; font-weight:400; color:#555; margin-top:.25rem;}
.nhan {display:inline-block; background:#eef3f9; border-radius:6px; padding:.2rem .65rem; margin:.15rem .3rem .15rem 0;}
.the-luat .phu {color:#555; font-size:.95rem; margin-top:.35rem;}
.bang {width:100%; border-collapse:collapse; font-size:1rem;}
.bang th {position:sticky; top:0; background:#eef3f9; text-align:left; font-weight:600; padding:.6rem .8rem;}
.bang td {border-bottom:1px solid #e7e7e7; padding:.6rem .8rem; vertical-align:top;}
.bang .so-lieu {text-align:right; white-space:nowrap; font-variant-numeric:tabular-nums;}
.the-cum {padding-bottom:1.1rem;}
.the-cum .ten {font-size:1.1rem; font-weight:600; line-height:1.35;}
.the-cum .so {font-size:1.9rem; font-weight:700; line-height:1.5;}
.the-cum .phu {color:#555; font-size:.95rem;}
</style>
"""


# ---- Định dạng số kiểu Việt Nam: 32.900 và 47,0% ----
def so(x, le=0):
    return f"{x:,.{le}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def phan_tram(x):
    return so(x, 1) + "%"


# ---- Khung trang ----
def tieu_de(ten, mo_ta):
    st.title(ten)
    st.markdown(f'<p class="mo-ta">{escape(mo_ta)}</p>', unsafe_allow_html=True)


def khung(key, ten, ghi_chu=None):
    """Thẻ trắng có tiêu đề, dùng: with khung(...):"""
    k = st.container(border=True, key=f"the_{key}")
    k.subheader(ten)
    if ghi_chu:
        k.caption(ghi_chu)
    return k


def the_luat(gia_tri, nhan_gia_tri, dieu_kien, phu):
    """Thẻ 1 luật: con số lớn bên trái, các điều kiện bên phải."""
    nhan = "".join(f'<span class="nhan">{escape(d)}</span>' for d in dieu_kien)
    st.markdown(f'<div class="the-luat"><div class="so">{escape(gia_tri)}<small>{escape(nhan_gia_tri)}</small></div>'
                f'<div>{nhan}<div class="phu">{escape(phu)}</div></div></div>', unsafe_allow_html=True)


def bang(d, cao=520):
    """Bảng tự xuống dòng để đọc trọn câu dài; cuộn bên trong khung. Cột số canh phải."""
    so_lieu = {c for c in d if d[c].map(lambda v: str(v)[:1].isdigit()).all()}
    lop = lambda c: ' class="so-lieu"' if c in so_lieu else ""
    dau = "".join(f"<th{lop(c)}>{escape(str(c))}</th>" for c in d)
    than = "".join("<tr>" + "".join(f"<td{lop(c)}>{escape(str(v))}</td>" for c, v in zip(d, r)) + "</tr>"
                   for r in d.itertuples(index=False, name=None))
    with st.container(height=cao, border=False):
        st.markdown(f'<table class="bang"><thead><tr>{dau}</tr></thead><tbody>{than}</tbody></table>',
                    unsafe_allow_html=True)


# ---- Biểu đồ ----
TRUC_SO = "replace(format(datum.value, ','), /,/g, '.')"


def _hien(bieu_do):
    bieu_do = (bieu_do.configure(font=PHONG, background="#ffffff")
               .configure_view(stroke=None)
               .configure_axis(labelFontSize=15, titleFontSize=15, labelColor=CHU_PHU, titleColor=CHU_PHU,
                               titleFontWeight="normal", gridColor=LUOI, domainColor=LUOI, tickColor=LUOI,
                               labelLimit=300)
               .configure_header(labelFontSize=16, labelColor=CHU)
               .configure_legend(labelFontSize=15, titleFontSize=15))
    st.altair_chart(bieu_do, width="stretch", theme=None)


def cot_ngang(s, ten, don_vi, mau=XANH, ty_le=False, trung_binh=None):
    """Biểu đồ thanh ngang. s: Series (tên -> giá trị), giữ nguyên thứ tự của s."""
    d = pd.DataFrame({"ten": s.index.astype(str), "gt": s.values})
    d["chu"] = d["gt"].map(phan_tram if ty_le else so)
    dinh = float(d["gt"].max()) * 1.2 or 1
    d["x_chu"] = d["gt"]
    if trung_binh is not None:                    # số nằm đè lên đường mức chung thì dời sang phải đường
        vuong = (d["gt"] <= trung_binh) & (d["gt"] > trung_binh - dinh * .17)
        d.loc[vuong, "x_chu"] = trung_binh
    thang = alt.Scale(domain=[0, dinh])
    goc = alt.Chart(d).encode(
        y=alt.Y("ten:N", sort=None, title=None, axis=alt.Axis(ticks=False, domain=False, labelColor=CHU)),
        tooltip=[alt.Tooltip("ten:N", title=ten), alt.Tooltip("chu:N", title=don_vi)])
    lop = goc.mark_bar(size=22, color=mau, cornerRadiusEnd=4).encode(x=alt.X("gt:Q", title=None, axis=None, scale=thang))
    lop += goc.mark_text(align="left", dx=6, fontSize=15, color=CHU).encode(
        x=alt.X("x_chu:Q", title=None, axis=None, scale=thang), text="chu:N")
    if trung_binh is not None:
        lop += (alt.Chart(pd.DataFrame({"x": [trung_binh]}))
                .mark_rule(strokeDash=[6, 4], strokeWidth=1.5, color=CHU_PHU).encode(x="x:Q"))
    _hien(lop.properties(height=alt.Step(38)))
    if trung_binh is not None:
        st.caption(f"Đường nét đứt: mức chung {phan_tram(trung_binh)}")


def cot_dung(s, ten, don_vi, cao=300):
    """Biểu đồ cột đứng, dùng cho chiều có thứ tự (giờ trong ngày)."""
    d = pd.DataFrame({"ten": s.index.astype(str), "gt": s.values})
    d["chu"] = d["gt"].map(so)
    _hien(alt.Chart(d).mark_bar(color=XANH, cornerRadiusEnd=4).encode(
        x=alt.X("ten:N", sort=None, title=ten, scale=alt.Scale(paddingInner=.25),
                axis=alt.Axis(labelAngle=0, ticks=False, values=list(d["ten"][::3]))),
        y=alt.Y("gt:Q", title=None, axis=alt.Axis(labelExpr=TRUC_SO, tickCount=5, domain=False, ticks=False)),
        tooltip=[alt.Tooltip("ten:N", title=ten), alt.Tooltip("chu:N", title=don_vi)]).properties(height=cao))


def duong(d, x, y, ten_x, ten_y, thoi_gian=False, le=0, tu_0=True, cao=300, loat=None):
    """Biểu đồ đường, rê chuột xem giá trị. loat: cột phân loại nếu có nhiều đường."""
    d = d.rename(columns={x: "x", y: "y"})                       # tên cột có dấu ngoặc làm Altair hiểu sai
    d["chu"] = d["y"].map(lambda v: so(v, le))
    kieu = "T" if thoi_gian else "O"
    truc = alt.Axis(format="%m/%Y", tickCount=10, grid=False) if thoi_gian else alt.Axis(labelAngle=0, grid=False)
    truc_y = alt.Axis(labelExpr=TRUC_SO if le == 0 else "replace(datum.label, '.', ',')", tickCount=5,
                      domain=False, ticks=False)
    tip = [alt.Tooltip(f"x:{kieu}", title=ten_x, **({"format": "%m/%Y"} if thoi_gian else {})),
           alt.Tooltip("chu:N", title=ten_y)]
    goc = alt.Chart(d).encode(x=alt.X(f"x:{kieu}", title=None if thoi_gian else ten_x, axis=truc),
                              y=alt.Y("y:Q", title=None, axis=truc_y, scale=alt.Scale(zero=tu_0)))
    mau = alt.value(XANH)
    if loat:
        mau = alt.Color(f"{loat}:N", sort=None, scale=alt.Scale(range=[XANH, CAM]),
                        legend=alt.Legend(title=None, orient="top", labelLimit=400))
        tip.insert(0, alt.Tooltip(f"{loat}:N", title="Loại"))
    _hien((goc.mark_line(strokeWidth=2, strokeCap="round", strokeJoin="round").encode(color=mau)
           + goc.mark_circle(size=80, opacity=1, stroke="#fff", strokeWidth=2).encode(color=mau, tooltip=tip)
           ).properties(height=cao))


def bang_nhiet(bang, ten_dong, ten_cot, don_vi):
    """Bảng chéo tô màu theo %: càng đậm giá trị càng lớn."""
    d = bang.rename_axis(index="dong", columns="cot").stack().rename("gt").reset_index()
    d["chu"] = d["gt"].map(phan_tram)
    goc = alt.Chart(d).encode(
        x=alt.X("cot:N", sort=None, title=None, axis=alt.Axis(orient="top", labelAngle=0, ticks=False, domain=False,
                                                              labelColor=CHU)),
        y=alt.Y("dong:N", sort=None, title=None, axis=alt.Axis(ticks=False, domain=False, labelColor=CHU)),
        tooltip=[alt.Tooltip("dong:N", title=ten_dong), alt.Tooltip("cot:N", title=ten_cot),
                 alt.Tooltip("chu:N", title=don_vi)])
    o = goc.mark_rect(stroke="#fff", strokeWidth=2, cornerRadius=4).encode(
        color=alt.Color("gt:Q", scale=alt.Scale(domain=[0, 33, 67, 100], range=DAI_XANH), legend=None))
    o += goc.mark_text(fontSize=15).encode(text="chu:N", color=alt.condition(
        alt.datum.gt > 60, alt.value("#ffffff"), alt.value(CHU)))
    _hien(o.properties(height=alt.Step(42)))


def diem_theo_cum(d, ten_cum):
    """Mỗi cụm 1 ô nhỏ, cùng thang đo để so sánh vị trí."""
    truc = alt.Axis(labels=False, ticks=False, tickCount=4, domain=False)
    mien_x = [float(d["PC1"].min()), float(d["PC1"].max())]
    mien_y = [float(d["PC2"].min()), float(d["PC2"].max())]
    for i in range(0, len(ten_cum), 3):
        for o, ten in zip(st.columns(3), ten_cum[i:i + 3]):
            with o:
                st.markdown(f"**{ten}**")
                _hien(alt.Chart(d[d["Cụm"] == ten]).mark_circle(size=30, opacity=.35, color=XANH).encode(
                    x=alt.X("PC1:Q", title=None, axis=truc, scale=alt.Scale(domain=mien_x)),
                    y=alt.Y("PC2:Q", title=None, axis=truc, scale=alt.Scale(domain=mien_y)),
                    tooltip=[alt.Tooltip("PC1:Q", format=".2f"), alt.Tooltip("PC2:Q", format=".2f")]
                ).properties(height=220))


st.markdown(CSS, unsafe_allow_html=True)


# =====================================================================
# 2. ĐỌC KHO + TÍNH TOÁN (lưu tạm để mở lại trang không phải tính lại)
# =====================================================================
@st.cache_resource                       # chỉ tạo kết nối 1 lần
def lay_engine():
    return etl.get_engine()


class KhoTrong(Exception):
    """CSDL đã có nhưng chưa nạp dữ liệu."""


@st.cache_data(show_spinner="Đang đọc dữ liệu từ kho...")
def doc_kho():
    df = etl.doc_kho(lay_engine())
    if df.empty:
        raise KhoTrong                   # báo lỗi thay vì trả bảng rỗng, để bảng rỗng không bị lưu tạm
    return df


@st.cache_data(show_spinner="Đang đọc 3 file Excel...")
def doc_du_lieu_goc():
    return etl.extract()


def du_lieu_mo_hinh(du):
    return pp.loc_du_lieu(doc_kho(), du)


@st.cache_data(show_spinner="Đang phân tích yếu tố ảnh hưởng...")
def chay_cay(du, sau, la):
    df = du_lieu_mo_hinh(du)
    X, y = pp.ma_hoa_onehot(df), pp.nhan_phan_lop(df)
    cay = dt.huan_luyen(X, y, sau, la)                           # cây cuối trên toàn bộ dữ liệu, để rút luật
    return {"danh_gia": dt.danh_gia(X, y, sau, la), "luat": dt.trich_luat(cay, X, y), "cay": cay,
            "quan_trong": dt.do_quan_trong(cay, X), "cot": X.head(0), "ty_le": 100 * y.mean()}


@st.cache_data(show_spinner="Đang so sánh độ sâu của cây...")
def so_sanh_do_sau(du):
    df = du_lieu_mo_hinh(du)
    return dt.chon_do_sau(pp.ma_hoa_onehot(df), pp.nhan_phan_lop(df))


@st.cache_data(show_spinner="Đang phân nhóm các vụ tai nạn...")
def chay_cum(du, k):
    from sklearn.decomposition import PCA
    df = du_lieu_mo_hinh(du)
    _, Z = pp.dac_trung_kmeans(df)
    nhan = km.phan_cum(Z, k)
    # PCA rút gọn 12 đặc trưng còn 2 để vẽ được các cụm (lấy mẫu 3.000 vụ)
    mau = pd.Series(range(len(Z))).sample(min(3000, len(Z)), random_state=0).values
    toa_do = PCA(n_components=2, random_state=0).fit_transform(Z[mau])
    diem = pd.DataFrame({"PC1": toa_do[:, 0], "PC2": toa_do[:, 1], "Cụm": [f"Cụm {c}" for c in nhan[mau]]})
    return nhan, km.ho_so_cum(df, nhan), diem


@st.cache_data(show_spinner="Đang so sánh số cụm...")
def so_sanh_k(du):
    return km.thu_nhieu_k(pp.dac_trung_kmeans(du_lieu_mo_hinh(du))[1])


@st.cache_data(show_spinner="Đang tìm luật kết hợp...")
def chay_luat(du, sup, conf, lift, ve_phai, dai):
    return ar.tim_luat(pp.tao_giao_dich(du_lieu_mo_hinh(du)), sup, conf, lift, ve_phai, dai)


@st.cache_resource(show_spinner="Đang huấn luyện mô hình dự đoán...")
def mo_hinh_du_doan(dung_tinh):
    return dd.huan_luyen(du_lieu_mo_hinh(True), dung_tinh)


@st.cache_resource(show_spinner="Đang phân nhóm hoàn cảnh...")
def nhom_hoan_canh():
    return dd.phan_nhom(du_lieu_mo_hinh(True))


# =====================================================================
# 3. HÀM DÙNG CHUNG CHO CÁC TRANG
# =====================================================================
def can_du_lieu():
    """Lấy dữ liệu kho; chưa có thì hiện hướng dẫn và dừng trang."""
    try:
        return doc_kho()
    except KhoTrong:
        st.info("Kho dữ liệu đang trống. Hãy nạp dữ liệu để xem kết quả phân tích.", icon=":material/database:")
    except Exception as loi:
        st.error("Chưa đọc được kho dữ liệu. Kiểm tra SQL Server đang chạy và CSDL đã được tạo.",
                 icon=":material/error:")
        with st.expander("Chi tiết lỗi"):
            st.code(str(loi))
    st.page_link(TRANG_DU_LIEU, label="Đến trang Quản lý dữ liệu", icon=":material/arrow_forward:")
    st.stop()


def chi_so(*cac_o):
    for cot, (ten, gia_tri, giai_thich) in zip(st.columns(len(cac_o)), cac_o):
        cot.metric(ten, gia_tri, border=True, help=giai_thich)


def ty_le_chet(df, cot, toi_thieu=100):
    """% vụ có người chết theo từng giá trị; bỏ 'Không rõ' và nhóm quá ít vụ."""
    d = df[df[cot] != KR].groupby(cot)["co_chet"].agg(["mean", "size"])
    return d.loc[d["size"] >= toi_thieu, "mean"].sort_values(ascending=False)


def nut_luu(key, ham_luu):
    if st.button("Lưu kết quả vào SQL Server", key=key, icon=":material/save:"):
        try:
            st.success(f"Đã lưu kết quả (RunID = {ham_luu()})")
        except Exception as loi:
            st.error(f"Không lưu được: {loi}")


def chon_du_lieu(key):
    return st.toggle("Chỉ dùng các vụ có đủ thông tin phương tiện", value=True, key=key,
                     help="File 8 tháng 2022 không có thông tin phương tiện, lỗi, thời tiết nên mặc định được loại ra.")


# =====================================================================
# 4. TRANG TỔNG QUAN
# =====================================================================
def trang_tong_quan():
    tieu_de("Tổng quan tai nạn giao thông đường bộ",
               "Số liệu các vụ tai nạn trên toàn quốc, nguồn Cục Cảnh sát giao thông.")
    df = can_du_lieu()
    df = df.assign(co_chet=(df["chet"] > 0) * 100.0)             # cột phụ để tính % vụ có người chết

    # ---- Bộ lọc áp dụng cho cả trang ----
    c1, c2 = st.columns(2)
    ds_nam = sorted(df["nam"].unique().tolist())
    ds_vung = [v for v in ["Bắc", "Trung", "Nam", KR] if v in set(df["vung"])]
    nam = c1.pills("Năm", ds_nam, selection_mode="multi", default=ds_nam)
    vung = c2.pills("Vùng", ds_vung, selection_mode="multi", default=ds_vung)
    df = df[df["nam"].isin(nam) & df["vung"].isin(vung)]
    if df.empty:
        st.warning("Hãy chọn ít nhất một năm và một vùng có dữ liệu.")
        st.stop()
    st.caption(f"Giai đoạn {df['ngay'].min():%d/%m/%Y} đến {df['ngay'].max():%d/%m/%Y}")

    chung = df["co_chet"].mean()
    chi_so(("Số vụ tai nạn", so(len(df)), None), ("Người chết", so(df["chet"].sum()), None),
           ("Người bị thương", so(df["bi_thuong"].sum()), None),
           ("Vụ có người chết", phan_tram(chung), "Tỷ lệ số vụ có ít nhất 1 người chết"))

    with khung("thang", "Số vụ tai nạn theo tháng",
                  "Dữ liệu bắt đầu từ 15/12/2019 và kết thúc ngày 14/8/2022, nên hai tháng đầu và cuối không đủ ngày."):
        thang = df.groupby(df["ngay"].dt.to_period("M").dt.to_timestamp()).size().rename("so_vu")
        duong(thang.rename_axis("thang_nam").reset_index(), "thang_nam", "so_vu", "Tháng", "Số vụ", thoi_gian=True)

    c1, c2 = st.columns(2)
    with c1, khung("gio", "Số vụ theo giờ trong ngày"):
        cot_dung(df.groupby("gio").size().reindex(range(24), fill_value=0), "Giờ", "Số vụ", cao=255)
    with c2, khung("khung_gio", "Tỷ lệ vụ có người chết theo khung giờ"):
        theo_khung = df.groupby("khung_gio")["co_chet"].mean()
        cot_ngang(theo_khung.reindex([k for k in KHUNG_GIO if k in theo_khung]), "Khung giờ", "Vụ có người chết",
                     CAM, ty_le=True, trung_binh=chung)

    with khung("muc_do", "Số vụ theo mức độ", "Nhẹ: không có người chết. Nghiêm trọng: 1 người chết. "
                  "Rất nghiêm trọng+: từ 2 người chết."):
        cot_ngang(df["muc_do3"].value_counts().reindex(MUC_DO, fill_value=0), "Mức độ", "Số vụ")

    c1, c2 = st.columns(2)
    with c1, khung("tinh", "10 tỉnh, thành phố nhiều vụ nhất", "Xếp theo số vụ được ghi nhận."):
        cot_ngang(df["tinh"].value_counts().head(10), "Tỉnh, thành phố", "Số vụ")
    with c2, khung("loi", "10 nhóm lỗi phổ biến nhất",
                      f"Không tính {so((df['nhom_loi'] == KR).sum())} vụ không rõ lỗi."):
        loi = df.loc[df["nhom_loi"] != KR, "nhom_loi"].value_counts().head(10)
        if loi.empty:
            st.write("Không có thông tin lỗi trong phần dữ liệu đang chọn.")
        else:
            cot_ngang(loi, "Nhóm lỗi", "Số vụ")

    c1, c2 = st.columns(2)
    for o, cot, ten in ((c1, "nhom_duong", "Loại đường"), (c2, "nhom_pt", "Phương tiện")):
        with o, khung(f"chet_{cot}", f"Tỷ lệ vụ có người chết theo {ten.lower()}",
                         "Chỉ gồm nhóm rõ thông tin và có từ 100 vụ."):
            s = ty_le_chet(df, cot)
            if s.empty:
                st.write("Không đủ thông tin trong phần dữ liệu đang chọn.")
            else:
                cot_ngang(s, ten, "Vụ có người chết", CAM, ty_le=True, trung_binh=chung)


# =====================================================================
# 5. TRANG YẾU TỐ NGHIÊM TRỌNG (DECISION TREE)
# =====================================================================
def trang_yeu_to():
    tieu_de("Yếu tố làm tai nạn nghiêm trọng",
               "Cây quyết định tìm những hoàn cảnh mà vụ tai nạn dễ có người chết nhất.")
    can_du_lieu()
    with st.expander("Tùy chỉnh mô hình", icon=":material/tune:"):
        du = chon_du_lieu("dt_loc")
        c1, c2 = st.columns(2)
        sau = c1.slider("Độ sâu tối đa của cây", 2, 10, 5)
        la = c2.slider("Số vụ tối thiểu cho mỗi luật", 10, 500, 50, step=10)
    kq = chay_cay(du, sau, la)
    dg, luat = kq["danh_gia"], kq["luat"]

    st.header("Hoàn cảnh nguy hiểm nhất")
    st.write(f"Mức chung là {phan_tram(kq['ty_le'])} số vụ có người chết. Các hoàn cảnh dưới đây có tỷ lệ cao nhất.")
    for luat_, so_vu, ty_le in luat.iloc[:3, :3].itertuples(index=False, name=None):
        the_luat(phan_tram(ty_le), "có người chết", luat_.removeprefix("NẾU ").split(" VÀ "),
                    f"{so(so_vu)} vụ trong dữ liệu")

    c1, c2 = st.columns([3, 2])
    with c1, khung("quan_trong", "Yếu tố ảnh hưởng nhiều nhất",
                      "Phần đóng góp của từng yếu tố vào việc phân biệt vụ nhẹ và vụ có người chết."):
        cot_ngang(kq["quan_trong"] * 100, "Yếu tố", "Đóng góp", ty_le=True)
    with c2, khung("tin_cay", "Độ tin cậy của mô hình", "Đo bằng kiểm định chéo 5 phần."):
        a, b = st.columns(2)
        a.metric("Độ chính xác", phan_tram(100 * dg["accuracy"]))
        b.metric("Mức cơ sở", phan_tram(100 * dg["baseline"]),
                 help="Độ chính xác nếu luôn đoán lớp đông nhất. Mô hình phải cao hơn mức này mới có ích.")
        a.metric("Recall", phan_tram(100 * dg["recall_nghiem_trong"]),
                 help="Trong các vụ thực sự có người chết, mô hình nhận ra bao nhiêu phần trăm")
        b.metric("F1", so(dg["f1_nghiem_trong"], 3), help="Điểm F1 của lớp có người chết")
        st.markdown("**Ma trận nhầm lẫn**")
        st.table(dg["ma_tran"].map(so))

    with khung("luat", f"Toàn bộ {len(luat)} luật"):
        if st.toggle("Chỉ hiện luật kết luận Nghiêm trọng+"):
            luat = luat[luat["Kết luận"] == "Nghiêm trọng+"]
        bang(pd.DataFrame({"Luật": luat["Luật"], "Số vụ": luat["Số vụ"].map(so),
                              "Có người chết": luat["Tỷ lệ nghiêm trọng (%)"].map(phan_tram),
                              "Kết luận": luat["Kết luận"]}))
    with st.expander("Hình cây quyết định (2 tầng đầu)", icon=":material/account_tree:"):
        hinh = dt.ve_cay(kq["cay"], kq["cot"], 2)
        for chu in hinh.axes[0].texts:
            chu.set_fontsize(15)
        st.pyplot(hinh)
        plt.close(hinh)
    with st.expander("Căn cứ chọn độ sâu của cây", icon=":material/query_stats:"):
        if st.toggle("So sánh các độ sâu từ 2 đến 8"):
            b = so_sanh_do_sau(du)
            d = b.melt("Độ sâu", ["Accuracy (huấn luyện)", "Accuracy (kiểm định)"], "Loại", "gt")
            d["gt"] *= 100
            duong(d, "Độ sâu", "gt", "Độ sâu", "Độ chính xác (%)", le=1, tu_0=False, loat="Loại")
            st.caption("Hai đường càng xa nhau thì cây càng học thuộc dữ liệu. "
                       "Nên chọn độ sâu mà điểm kiểm định không còn tăng đáng kể.")
            st.dataframe(b.round(3), hide_index=True, width="stretch")
    nut_luu("dt_luu", lambda: dt.luu(lay_engine(), {"max_depth": sau, "min_leaf": la},
                                     f"accuracy={dg['accuracy']:.3f}", kq["luat"]))


# =====================================================================
# 6. TRANG PHÂN NHÓM TAI NẠN (K-MEANS)
# =====================================================================
def ten_cum(d):
    """Đặt tên ngắn cho 1 cụm theo phương tiện chính, thời điểm và hậu quả."""
    xe = d["nhom_pt"].value_counts(normalize=True)
    dem, chet = (d["ban_dem"] == "Ban đêm").mean(), (d["muc_do2"] == pp.LOP_NANG).mean()
    return (f"{xe.index[0] if xe.iloc[0] >= .5 else 'Nhiều loại xe'}, "
            f"{'ban đêm' if dem >= .7 else 'ban ngày' if dem <= .3 else 'cả ngày và đêm'}, "
            f"{'đa số có người chết' if chet >= .7 else 'ít vụ có người chết' if chet <= .3 else 'hậu quả trung bình'}")


def trang_phan_nhom():
    tieu_de("Phân nhóm các vụ tai nạn",
               "K-Means gom các vụ có hoàn cảnh và hậu quả giống nhau thành từng cụm.")
    can_du_lieu()
    with st.expander("Tùy chỉnh phân nhóm", icon=":material/tune:"):
        du = chon_du_lieu("km_loc")
        k = st.slider("Số cụm", 2, 8, 5)
    df = du_lieu_mo_hinh(du)
    nhan, hs, diem = chay_cum(du, k)

    for i in range(0, k, 3):                                     # mỗi hàng 3 thẻ
        for o, c in zip(st.columns(3), hs.index[i:i + 3]):
            with o, st.container(border=True, key=f"the_cum_{c}", height="stretch"):
                st.markdown(f'<div class="the-cum"><div class="ten">Cụm {c}: {ten_cum(df[nhan == c])}</div>'
                            f'<div class="so">{so(hs.loc[c, "Số vụ"])} vụ</div>'
                            f'<div class="phu">Chiếm {phan_tram(hs.loc[c, "Tỷ lệ (%)"])} tổng số vụ</div></div>',
                            unsafe_allow_html=True)

    ten_ngan = [f"Cụm {c}" for c in hs.index]
    with khung("cum_chet", "Tỷ lệ vụ có người chết của từng cụm"):
        cot_ngang(hs["% có người chết"].set_axis(ten_ngan), "Cụm", "Vụ có người chết", CAM, ty_le=True,
                     trung_binh=100 * (df["chet"] > 0).mean())
    with khung("dac_diem", "Đặc điểm của từng cụm",
                  "Tỷ lệ vụ trong cụm có đặc điểm tương ứng. Màu càng đậm tỷ lệ càng cao."):
        cot = {"% mô tô": "Mô tô", "% ô tô con": "Ô tô con", "% quốc lộ": "Quốc lộ", "% ban đêm": "Ban đêm",
               "% người với xe": "Người với xe"}
        bang_nhiet(hs[list(cot)].rename(columns=cot).set_axis(ten_ngan), "Cụm", "Đặc điểm", "Tỷ lệ")
    with khung("pca", "Vị trí các cụm", "Mỗi điểm là một vụ (mẫu tối đa 3.000 vụ), rút gọn về 2 chiều bằng PCA. "
                  "Các ô dùng chung thang đo nên so sánh được vị trí với nhau."):
        diem_theo_cum(diem, ten_ngan)
    with st.expander("Bảng hồ sơ cụm đầy đủ", icon=":material/table:"):
        st.dataframe(hs, width="stretch")
    with st.expander("Căn cứ chọn số cụm", icon=":material/query_stats:"):
        if st.toggle("So sánh số cụm từ 2 đến 8"):
            b = so_sanh_k(du)
            c1, c2 = st.columns(2)
            with c1:
                st.markdown("**SSE:** tìm điểm mà đường bắt đầu thoải dần")
                duong(b, "k", "SSE (inertia)", "Số cụm", "SSE", tu_0=False)
            with c2:
                st.markdown("**Silhouette:** càng cao, các cụm càng tách biệt")
                duong(b, "k", "Silhouette", "Số cụm", "Silhouette", le=3, tu_0=False)
    nut_luu("km_luu", lambda: km.luu(lay_engine(), k, f"{k} cụm", df, nhan, hs))


# =====================================================================
# 7. TRANG LUẬT KẾT HỢP (APRIORI)
# =====================================================================
def trang_luat():
    tieu_de("Các yếu tố thường đi cùng nhau",
               "Luật kết hợp Apriori cho biết những hoàn cảnh nào hay xuất hiện cùng một mức độ tai nạn.")
    can_du_lieu()
    ket_luan = {"Vụ có người chết": "Mức độ = Nghiêm trọng+", "Vụ nhẹ": "Mức độ = Nhẹ", "Mọi kết luận": None}
    chon = st.radio("Xem luật dẫn tới", list(ket_luan), horizontal=True)
    with st.expander("Tùy chỉnh ngưỡng", icon=":material/tune:"):
        du = chon_du_lieu("ar_loc")
        c1, c2, c3, c4 = st.columns(4)
        sup = c1.number_input("Support tối thiểu", 0.01, 0.5, 0.03, 0.01, help="Tỷ lệ vụ có đủ cả hai vế")
        conf = c2.number_input("Confidence tối thiểu", 0.1, 1.0, 0.5, 0.05,
                               help="Trong các vụ có vế trái, bao nhiêu phần có vế phải")
        lift = c3.number_input("Lift tối thiểu", 1.0, 3.0, 1.1, 0.05, help="Cao gấp mấy lần so với mức chung")
        dai = c4.slider("Số yếu tố tối đa", 2, 5, 4)
    luat, so_tap = chay_luat(du, sup, conf, lift, ket_luan[chon], dai)
    if luat.empty:
        st.info("Không có luật nào đạt ngưỡng. Hãy giảm support, confidence hoặc lift.")
        return
    chi_so(("Số luật tìm được", so(len(luat)), None),
           ("Tập yếu tố phổ biến", so(so_tap), "Số nhóm yếu tố đạt ngưỡng support"),
           ("Lift cao nhất", so(luat["Lift"].max(), 2), "Cao gấp mấy lần so với mức chung"))
    st.header("Luật mạnh nhất")
    for trai, phai, s, c, l in luat.head(5).itertuples(index=False, name=None):
        the_luat(phan_tram(100 * c), "độ tin cậy", trai.split(" VÀ "),
                    f"Dẫn tới: {phai}. Cao gấp {so(l, 2)} lần mức chung, gặp ở {phan_tram(100 * s)} số vụ.")
    with khung("luat_kh", "Toàn bộ luật"):
        bang(luat.assign(Support=(luat["Support"] * 100).map(phan_tram),
                            Confidence=(luat["Confidence"] * 100).map(phan_tram),
                            Lift=luat["Lift"].map(lambda v: so(v, 2))))
    nut_luu("ar_luu", lambda: ar.luu(lay_engine(), {"support": sup, "confidence": conf, "lift": lift,
                                                    "max_len": dai}, luat))


# =====================================================================
# 7B. TRANG DỰ ĐOÁN NGUY CƠ
# =====================================================================
def trang_du_doan():
    tieu_de("Dự đoán nguy cơ có người chết",
               "Nếu tai nạn xảy ra trong hoàn cảnh này thì khả năng có người chết là bao nhiêu.")
    df = can_du_lieu()
    mau = du_lieu_mo_hinh(True)
    if mau.empty:
        st.info("Chưa có vụ nào đủ thông tin phương tiện để huấn luyện.")
        return
    st.warning("Công cụ tham khảo, học từ các vụ đã ghi nhận đến tháng 8/2022. Không dự đoán tai nạn có xảy ra "
               "hay không, không kết luận lỗi của ai.", icon=":material/info:")

    def ds(cot):                                   # các giá trị có trong dữ liệu, 'Không rõ' để cuối
        return sorted(mau[cot].unique(), key=lambda v: (v == KR, v))

    def chon(o, nhan, cot, mac_dinh):
        gt = ds(cot)
        return o.selectbox(nhan, gt, index=gt.index(mac_dinh) if mac_dinh in gt else 0, key=f"dd_{cot}")

    with khung("dd_vao", "Hoàn cảnh cần đánh giá", "Mục nào chưa biết thì chọn 'Không rõ' nếu có."):
        dung_tinh = st.toggle("Dùng thông tin tỉnh, thành phố", value=True, key="dd_dung_tinh",
                              help="Tỷ lệ giữa các tỉnh có thể do cách ghi nhận khác nhau. Tắt để xem kết quả không dựa vào tỉnh.")
        c1, c2, c3, c4 = st.columns(4)
        ds_tinh = ds("tinh")
        tinh = c1.selectbox("Tỉnh, thành phố", ds_tinh, index=ds_tinh.index("Hà Nội") if "Hà Nội" in ds_tinh else 0,
                            key="dd_tinh", disabled=not dung_tinh)
        gio = c2.selectbox("Giờ", list(range(24)), index=20, format_func=lambda g: f"{g} giờ", key="dd_gio")
        thang = c3.selectbox("Tháng", list(range(1, 13)), key="dd_thang")
        xe = chon(c4, "Phương tiện", "nhom_pt", "Mô tô, xe máy")
        c1, c2, c3, c4 = st.columns(4)
        duong_ = chon(c1, "Loại đường", "loai_duong", "Quốc lộ")
        thoi_tiet = chon(c2, "Thời tiết", "nhom_thoi_tiet", KR)
        dang = chon(c3, "Dạng đường", "dang_duong", "Thẳng - Phẳng")
        mat = chon(c4, "Mặt đường", "mat_duong", "Bê tông nhựa")

    ho_so = {"tinh": tinh, "gio": gio, "thang": thang, "nhom_pt": xe, "loai_duong": duong_,
             "nhom_thoi_tiet": thoi_tiet, "dang_duong": dang, "mat_duong": mat}
    mo_hinh = mo_hinh_du_doan(dung_tinh)
    kq = dd.du_doan(mo_hinh, ho_so)

    chi_so(("Khả năng có người chết", phan_tram(kq["xac_suat"]), "Tỷ lệ vụ có người chết trong lá của cây"),
           ("Mức nguy cơ", dd.muc_nguy_co(kq["xac_suat"]),
            f"Thấp dưới {dd.NGUONG_THAP}%, cao trên {dd.NGUONG_CAO}%"),
           ("Mức chung", phan_tram(kq["muc_chung"]), None),
           ("Số vụ làm căn cứ", so(kq["so_vu"]), "Số vụ trong quá khứ thỏa cùng các điều kiện"))

    c1, c2 = st.columns(2)
    with c1, khung("dd_tac_dong", "Yếu tố tác động",
                      "Số điểm phần trăm mỗi yếu tố làm tăng (+) hoặc giảm (-) so với mức chung."):
        d = kq["tac_dong"].head(5)
        bang(pd.DataFrame({"Yếu tố": d.index,
                           "Tác động": [("+" if v >= 0 else "-") + so(abs(v), 1) + " điểm" for v in d]}), cao=260)
    with c2, khung("dd_luat", "Điều kiện cây đã dùng"):
        for dk in kq["dieu_kien"]:
            st.markdown(f"- {escape(dk)}")

    nhom = nhom_hoan_canh()
    c, h = dd.tim_nhom(nhom, ho_so)
    c1, c2 = st.columns(2)
    with c1, khung("dd_nhom", f"Nhóm vụ tương tự: cụm {c}",
                      f"K-Means {nhom['k']} cụm, chỉ dựa trên hoàn cảnh. Silhouette {so(nhom['silhouette'], 3)}."):
        st.markdown(f"- {so(h['so_vu'])} vụ, **{phan_tram(h['co_chet'])}** có người chết\n"
                    f"- Phương tiện chính: {h['xe']} ({phan_tram(h['ty_le_xe'])})\n"
                    f"- Loại đường chính: {h['duong']} ({phan_tram(h['ty_le_duong'])})\n"
                    f"- Ban đêm: {phan_tram(h['ban_dem'])}")
    nhom_duong = etl._nhom_duong(duong_)
    khung_gio = df.loc[df["gio"] == gio, "khung_gio"]
    loi = dd.loi_thuong_gap(df, nhom_duong, xe, khung_gio.iloc[0] if len(khung_gio) else None)
    with c2, khung("dd_loi", "Lỗi thường gặp trong hoàn cảnh này",
                      f"Thống kê, không phải dự đoán. {loi['pham_vi']}: {so(loi['so_vu'])} vụ rõ lỗi, "
                      f"{so(loi['khong_ro'])} vụ không rõ."):
        if loi["ty_le"].empty:
            st.write("Không có vụ nào rõ lỗi.")
        else:
            cot_ngang(loi["ty_le"], "Nhóm lỗi", "Tỷ lệ", ty_le=True)

    dg = mo_hinh["danh_gia"]
    with st.expander("Độ tin cậy của mô hình", icon=":material/query_stats:"):
        st.caption(f"Học trên 80% vụ đầu, kiểm tra trên {so(dg['so_vu_kiem_tra'])} vụ từ "
                   f"{dg['tu_ngay']:%d/%m/%Y}. Ngưỡng phân lớp 50%.")
        chi_so(("AUC", so(dg["auc"], 3), "0,5 là đoán mò, 1 là hoàn hảo"),
               ("Độ chính xác", phan_tram(100 * dg["accuracy"]), None),
               ("Mức cơ sở", phan_tram(100 * dg["baseline"]), "Luôn đoán lớp đông nhất"),
               ("Recall", phan_tram(100 * dg["recall"]), "Phần vụ chết người được nhận ra"))
        st.table(dg["ma_tran"].map(so))
        st.markdown("**Xác suất dự đoán so với thực tế (5 nhóm)**")
        s = dg["do_sat"] * 100
        st.dataframe(pd.DataFrame({"Dự đoán trung bình": s["du_doan"].map(phan_tram),
                                   "Thực tế": s["thuc_te"].map(phan_tram)}), hide_index=True)


# =====================================================================
# 8. TRANG QUẢN LÝ DỮ LIỆU
# =====================================================================
def chay_etl():
    engine = lay_engine()
    with st.status("Đang nạp dữ liệu...", expanded=True) as trang_thai:
        st.write("Đọc 3 file Excel")
        raw, _ = etl.extract()
        etl.nap_staging(engine, raw)                             # lưu bản thô vào stg.TaiNan_Raw
        st.write(f"Làm sạch {so(len(raw))} dòng")
        sach, nhat_ky = etl.clean(raw)
        kq = etl.transform(sach)
        etl.THU_MUC_PROCESSED.mkdir(parents=True, exist_ok=True)
        kq.to_csv(etl.THU_MUC_PROCESSED / "tai_nan_da_xu_ly.csv", index=False, encoding="utf-8-sig")
        st.write("Nạp vào kho SQL Server")
        so_dong = etl.load(engine, kq)
        trang_thai.update(label="Đã nạp xong dữ liệu", state="complete", expanded=False)
    st.cache_data.clear()                                        # các trang sau đọc lại dữ liệu mới
    st.cache_resource.clear()                                    # huấn luyện lại mô hình dự đoán
    st.session_state["etl"] = (nhat_ky, so_dong)


def trang_du_lieu():
    tieu_de("Quản lý dữ liệu", "Nạp dữ liệu từ file Excel vào kho và xem dữ liệu gốc.")
    with khung("nap", "Nạp dữ liệu vào kho"):
        st.write(f"Máy chủ **{etl.CAU_HINH['server']}**, cơ sở dữ liệu **{etl.CAU_HINH['database']}**")
        try:
            st.success(f"Kho đang có {so(len(doc_kho()))} vụ tai nạn.", icon=":material/check_circle:")
        except KhoTrong:
            st.info("Đã kết nối. Kho chưa có dữ liệu.", icon=":material/database:")
        except Exception as loi:
            st.error(f"Chưa đọc được kho: {loi}", icon=":material/error:")
        st.caption("Nạp lại sẽ xóa dữ liệu kho và các kết quả phân tích đã lưu, rồi nạp từ đầu.")
        c1, c2, _ = st.columns([1, 1, 2])
        if c1.button("Nạp dữ liệu", type="primary", icon=":material/upload:", width="stretch"):
            xong = False
            try:
                chay_etl()
                xong = True
            except Exception as loi:
                st.error(f"Nạp dữ liệu bị lỗi: {loi}")
            if xong:
                st.rerun()
        if c2.button("Làm mới", icon=":material/refresh:", width="stretch",
                     help="Đọc lại kho nếu dữ liệu vừa được thay đổi từ bên ngoài"):
            st.cache_data.clear()
            st.cache_resource.clear()
            st.rerun()
    if "etl" in st.session_state:
        nhat_ky, so_dong = st.session_state["etl"]
        c1, c2 = st.columns(2)
        with c1, khung("nhat_ky", "Kết quả làm sạch"):
            st.dataframe(pd.DataFrame(nhat_ky, columns=["Bước", "Số dòng còn lại", "Ghi chú"]), hide_index=True)
        with c2, khung("so_dong", "Số dòng đã nạp"):
            st.dataframe(pd.DataFrame(so_dong.items(), columns=["Bảng", "Số dòng"]), hide_index=True)
    with khung("goc", "Dữ liệu gốc"):
        if st.toggle("Đọc 3 file Excel gốc", help="Mất khoảng 20 giây ở lần đầu"):
            raw, thong_ke = doc_du_lieu_goc()
            st.dataframe(pd.DataFrame(thong_ke).set_axis(["File", "Số dòng", "Số cột có dữ liệu"], axis=1),
                         hide_index=True)
            ten = {k: v.split("|")[-1] for k, v in etl.CAC_COT_CAN.items()}
            st.markdown("**Tỷ lệ ô trống theo cột**")
            cot_ngang((raw.drop(columns="nguon").isna().mean() * 100).sort_values(ascending=False).rename(ten),
                         "Cột", "Ô trống", ty_le=True)
            st.markdown("**20 dòng đầu**")
            st.dataframe(raw.head(20).astype("string").rename(columns=ten))
    with st.expander("Cấu trúc kho dữ liệu", icon=":material/schema:"):
        st.dataframe(pd.DataFrame([{"Bảng": b.fullname, "Cột": ", ".join(c.name for c in b.columns)}
                                   for b in etl.md.sorted_tables]), hide_index=True, width="stretch")


# =====================================================================
# 9. MENU
# =====================================================================
TRANG_DU_LIEU = st.Page(trang_du_lieu, title="Quản lý dữ liệu", icon=":material/database:", url_path="du-lieu")
st.navigation({
    "Kết quả phân tích": [
        st.Page(trang_tong_quan, title="Tổng quan", icon=":material/dashboard:", default=True),
        st.Page(trang_yeu_to, title="Yếu tố nghiêm trọng", icon=":material/warning:", url_path="yeu-to"),
        st.Page(trang_du_doan, title="Dự đoán nguy cơ", icon=":material/query_stats:", url_path="du-doan"),
        st.Page(trang_phan_nhom, title="Phân nhóm tai nạn", icon=":material/bubble_chart:", url_path="phan-nhom"),
        st.Page(trang_luat, title="Luật kết hợp", icon=":material/link:", url_path="luat-ket-hop")],
    "Hệ thống": [TRANG_DU_LIEU],
}).run()
