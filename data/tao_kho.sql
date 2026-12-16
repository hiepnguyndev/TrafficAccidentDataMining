-- =====================================================================
-- tao_kho.sql - SCRIPT T-SQL TẠO KHO DỮ LIỆU (sinh tự động từ etl/etl.py)
-- Mở bằng SSMS và bấm Execute (F5) một lần để tạo CSDL, trước khi chạy ứng dụng.
-- =====================================================================
IF DB_ID('TaiNanGT_DW') IS NULL CREATE DATABASE [TaiNanGT_DW];
GO
USE [TaiNanGT_DW];
GO
-- 3 schema: stg = dữ liệu thô, dw = kho dữ liệu (star schema), mining = kết quả khai phá
IF SCHEMA_ID('stg') IS NULL EXEC('CREATE SCHEMA stg');
IF SCHEMA_ID('dw') IS NULL EXEC('CREATE SCHEMA dw');
IF SCHEMA_ID('mining') IS NULL EXEC('CREATE SCHEMA mining');
GO

-- BẢNG CHIỀU: dw.DimDiaDiem
CREATE TABLE dw.[DimDiaDiem] (
	[DiaDiemKey] INTEGER NOT NULL IDENTITY, 
	[Tinh] NVARCHAR(60) NULL, 
	[Vung] NVARCHAR(20) NULL, 
	PRIMARY KEY ([DiaDiemKey])
);
GO

-- BẢNG CHIỀU: dw.DimDieuKienDuong
CREATE TABLE dw.[DimDieuKienDuong] (
	[DieuKienKey] INTEGER NOT NULL IDENTITY, 
	[DangDuong] NVARCHAR(60) NULL, 
	[MatDuong] NVARCHAR(60) NULL, 
	[MatDo] NVARCHAR(40) NULL, 
	PRIMARY KEY ([DieuKienKey])
);
GO

-- BẢNG CHIỀU: dw.DimGio
CREATE TABLE dw.[DimGio] (
	[GioKey] INTEGER NOT NULL, 
	[KhungGio] NVARCHAR(30) NULL, 
	[BanDem] NVARCHAR(20) NULL, 
	PRIMARY KEY ([GioKey])
);
GO

-- BẢNG CHIỀU: dw.DimHinhThucVaCham
CREATE TABLE dw.[DimHinhThucVaCham] (
	[HinhThucKey] INTEGER NOT NULL IDENTITY, 
	[HinhThuc] NVARCHAR(60) NULL, 
	PRIMARY KEY ([HinhThucKey])
);
GO

-- BẢNG CHIỀU: dw.DimLoaiDuong
CREATE TABLE dw.[DimLoaiDuong] (
	[LoaiDuongKey] INTEGER NOT NULL IDENTITY, 
	[LoaiDuongGoc] NVARCHAR(60) NULL, 
	[NhomDuong] NVARCHAR(40) NULL, 
	[NoiThi] NVARCHAR(30) NULL, 
	PRIMARY KEY ([LoaiDuongKey])
);
GO

-- BẢNG CHIỀU: dw.DimMucDo
CREATE TABLE dw.[DimMucDo] (
	[MucDoKey] INTEGER NOT NULL IDENTITY, 
	[PhanLoaiGoc] NVARCHAR(60) NULL, 
	[MucDo2] NVARCHAR(30) NULL, 
	[MucDo3] NVARCHAR(40) NULL, 
	PRIMARY KEY ([MucDoKey])
);
GO

-- BẢNG CHIỀU: dw.DimNguyenNhan
CREATE TABLE dw.[DimNguyenNhan] (
	[NguyenNhanKey] INTEGER NOT NULL IDENTITY, 
	[LoiGoc] NVARCHAR(500) NULL, 
	[NhomLoi] NVARCHAR(60) NULL, 
	PRIMARY KEY ([NguyenNhanKey])
);
GO

-- BẢNG CHIỀU: dw.DimPhuongTien
CREATE TABLE dw.[DimPhuongTien] (
	[PhuongTienKey] INTEGER NOT NULL IDENTITY, 
	[NhomPT] NVARCHAR(60) NULL, 
	PRIMARY KEY ([PhuongTienKey])
);
GO

-- BẢNG CHIỀU: dw.DimThoiGian
CREATE TABLE dw.[DimThoiGian] (
	[DateKey] INTEGER NOT NULL, 
	[Ngay] DATETIME NULL, 
	[Thang] INTEGER NULL, 
	[Quy] INTEGER NULL, 
	[Nam] INTEGER NULL, 
	[Thu] NVARCHAR(20) NULL, 
	[CuoiTuan] NVARCHAR(20) NULL, 
	PRIMARY KEY ([DateKey])
);
GO

-- BẢNG CHIỀU: dw.DimThoiTiet
CREATE TABLE dw.[DimThoiTiet] (
	[ThoiTietKey] INTEGER NOT NULL IDENTITY, 
	[ThoiTietGoc] NVARCHAR(60) NULL, 
	[NhomThoiTiet] NVARCHAR(40) NULL, 
	PRIMARY KEY ([ThoiTietKey])
);
GO

-- KẾT QUẢ KHAI PHÁ: mining.ModelRun
CREATE TABLE mining.[ModelRun] (
	[RunID] INTEGER NOT NULL IDENTITY, 
	[ThuatToan] NVARCHAR(40) NULL, 
	[ThamSo] NVARCHAR(1000) NULL, 
	[KetQua] NVARCHAR(1000) NULL, 
	[ThoiGian] DATETIME NULL DEFAULT CURRENT_TIMESTAMP, 
	PRIMARY KEY ([RunID])
);
GO

-- BẢNG FACT: dw.FactTaiNan
CREATE TABLE dw.[FactTaiNan] (
	[TaiNanKey] INTEGER NOT NULL IDENTITY, 
	[DateKey] INTEGER NULL, 
	[GioKey] INTEGER NULL, 
	[DiaDiemKey] INTEGER NULL, 
	[LoaiDuongKey] INTEGER NULL, 
	[PhuongTienKey] INTEGER NULL, 
	[HinhThucKey] INTEGER NULL, 
	[ThoiTietKey] INTEGER NULL, 
	[NguyenNhanKey] INTEGER NULL, 
	[DieuKienKey] INTEGER NULL, 
	[MucDoKey] INTEGER NULL, 
	[SoNguoiChet] INTEGER NULL, 
	[SoNguoiBiThuong] INTEGER NULL, 
	[SoThuongNang] INTEGER NULL, 
	[SoVu] INTEGER NULL, 
	[NguonFile] NVARCHAR(40) NULL, 
	PRIMARY KEY ([TaiNanKey]), 
	FOREIGN KEY([DateKey]) REFERENCES dw.[DimThoiGian] ([DateKey]), 
	FOREIGN KEY([GioKey]) REFERENCES dw.[DimGio] ([GioKey]), 
	FOREIGN KEY([DiaDiemKey]) REFERENCES dw.[DimDiaDiem] ([DiaDiemKey]), 
	FOREIGN KEY([LoaiDuongKey]) REFERENCES dw.[DimLoaiDuong] ([LoaiDuongKey]), 
	FOREIGN KEY([PhuongTienKey]) REFERENCES dw.[DimPhuongTien] ([PhuongTienKey]), 
	FOREIGN KEY([HinhThucKey]) REFERENCES dw.[DimHinhThucVaCham] ([HinhThucKey]), 
	FOREIGN KEY([ThoiTietKey]) REFERENCES dw.[DimThoiTiet] ([ThoiTietKey]), 
	FOREIGN KEY([NguyenNhanKey]) REFERENCES dw.[DimNguyenNhan] ([NguyenNhanKey]), 
	FOREIGN KEY([DieuKienKey]) REFERENCES dw.[DimDieuKienDuong] ([DieuKienKey]), 
	FOREIGN KEY([MucDoKey]) REFERENCES dw.[DimMucDo] ([MucDoKey])
);
GO

-- KẾT QUẢ KHAI PHÁ: mining.AssociationRule
CREATE TABLE mining.[AssociationRule] (
	[ID] INTEGER NOT NULL IDENTITY, 
	[RunID] INTEGER NULL, 
	[VeTrai] NVARCHAR(500) NULL, 
	[VePhai] NVARCHAR(200) NULL, 
	[Support] FLOAT NULL, 
	[Confidence] FLOAT NULL, 
	[Lift] FLOAT NULL, 
	PRIMARY KEY ([ID]), 
	FOREIGN KEY([RunID]) REFERENCES mining.[ModelRun] ([RunID])
);
GO

-- KẾT QUẢ KHAI PHÁ: mining.ClusterProfile
CREATE TABLE mining.[ClusterProfile] (
	[ID] INTEGER NOT NULL IDENTITY, 
	[RunID] INTEGER NULL, 
	[ClusterID] INTEGER NULL, 
	[SoVu] INTEGER NULL, 
	[TyLe] FLOAT NULL, 
	[ChetTrungBinh] FLOAT NULL, 
	[BiThuongTrungBinh] FLOAT NULL, 
	[TyLeNghiemTrong] FLOAT NULL, 
	[MoTa] NVARCHAR(500) NULL, 
	PRIMARY KEY ([ID]), 
	FOREIGN KEY([RunID]) REFERENCES mining.[ModelRun] ([RunID])
);
GO

-- KẾT QUẢ KHAI PHÁ: mining.ClusterResult
CREATE TABLE mining.[ClusterResult] (
	[ID] INTEGER NOT NULL IDENTITY, 
	[RunID] INTEGER NULL, 
	[TaiNanKey] INTEGER NULL, 
	[ClusterID] INTEGER NULL, 
	PRIMARY KEY ([ID]), 
	FOREIGN KEY([RunID]) REFERENCES mining.[ModelRun] ([RunID])
);
GO

-- KẾT QUẢ KHAI PHÁ: mining.TreeRule
CREATE TABLE mining.[TreeRule] (
	[ID] INTEGER NOT NULL IDENTITY, 
	[RunID] INTEGER NULL, 
	[Luat] NVARCHAR(1000) NULL, 
	[SoVu] INTEGER NULL, 
	[TyLeNghiemTrong] FLOAT NULL, 
	PRIMARY KEY ([ID]), 
	FOREIGN KEY([RunID]) REFERENCES mining.[ModelRun] ([RunID])
);
GO

-- (stg.TaiNan_Raw được tạo tự động khi chạy ETL, mọi cột dạng NVARCHAR(500))
-- VIEW bảng phẳng dùng cho OLAP và khai phá
CREATE OR ALTER VIEW dw.vw_TaiNan_Flat AS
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
JOIN dw.DimMucDo m          ON f.MucDoKey = m.MucDoKey;
GO
