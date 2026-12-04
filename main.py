# -*- coding: utf-8 -*-
"""
电商销售数据分析与可视化系统
=========================================================
实训项目：对电商订单数据做清洗、统计分析，并输出可视化图表。

程序结构（与记录册 1.3 数据模型与接口完全对应）：
  数据组：load_data()  /  clean_data()
  分析组：sales_trend() / region_rank() / category_share()
  输出组：export_result()

数据表（SQLite，3 张）：categories / products / orders

运行方式：python main.py
"""

import os
import csv
import sqlite3
from collections import defaultdict
from datetime import date, timedelta

import pandas as pd
import matplotlib
matplotlib.use("Agg")            # 无窗口环境下也能保存图片
import matplotlib.pyplot as plt

# 让 matplotlib 显示中文（Windows 用微软雅黑 / 黑体）
plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "SimSun"]
plt.rcParams["axes.unicode_minus"] = False

# ---------- 路径配置：全部使用本文件所在目录，换台电脑也能跑 ----------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
OUT_DIR = os.path.join(BASE_DIR, "output")
CSV_PATH = os.path.join(DATA_DIR, "orders.csv")
DB_PATH = os.path.join(DATA_DIR, "sales.db")
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(OUT_DIR, exist_ok=True)


# =====================================================================
# 0. 生成样例数据（仅第一次运行时执行，保证项目开箱即用、无需另找数据）
# =====================================================================
def generate_sample_data():
    """生成一份可复现的电商订单样例数据 data/orders.csv（约 600 条）。"""
    if os.path.exists(CSV_PATH):
        return

    categories = ["数码配件", "家居用品", "办公文具", "服饰箱包"]
    products = {
        "数码配件": [("无线鼠标", 89.0), ("机械键盘", 299.0), ("蓝牙耳机", 199.0)],
        "家居用品": [("保温杯", 69.0), ("收纳盒", 39.0), ("台灯", 129.0)],
        "办公文具": [("笔记本", 15.0), ("中性笔", 6.0), ("文件夹", 12.0)],
        "服饰箱包": [("帆布包", 59.0), ("T恤", 79.0), ("围巾", 49.0)],
    }
    provinces = ["广东省", "浙江省", "江苏省", "上海市", "北京市", "四川省", "湖北省", "福建省"]

    rows = []
    start = date(2025, 1, 1)
    # 固定种子 -> 每次生成的数据完全一致，方便复现与核对
    import random
    random.seed(2025)
    for i in range(600):
        cat = random.choice(categories)
        pname, price = random.choice(products[cat])
        prov = random.choice(provinces)
        qty = random.randint(1, 5)
        d = start + timedelta(days=random.randint(0, 364))
        amount = round(price * qty, 2)
        rows.append(
            {
                "订单号": f"OD{i + 1:05d}",
                "日期": d.isoformat(),
                "商品名": pname,
                "品类": cat,
                "省份": prov,
                "数量": qty,
                "单价": price,
                "销售额": amount,
            }
        )

    # 故意掺入 3 条脏数据，用于演示 clean_data() 的清洗效果
    rows[10]["销售额"] = ""
    rows[50]["数量"] = -2
    rows[100]["省份"] = ""

    with open(CSV_PATH, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f"[生成] 样例数据已写入：{CSV_PATH}（{len(rows)} 条）")


# =====================================================================
# 数据组
# =====================================================================
def load_data():
    """数据组-1：从 CSV 读取数据，并建立 SQLite 三张表导入。"""
    df = pd.read_csv(CSV_PATH)

    # 建立三张表：categories / products / orders
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    # 每次重建三张表，避免程序跑第二遍时数据重复插进去
    cur.execute("DROP TABLE IF EXISTS orders")
    cur.execute("DROP TABLE IF EXISTS products")
    cur.execute("DROP TABLE IF EXISTS categories")
    cur.execute("CREATE TABLE categories (category_id INTEGER PRIMARY KEY, name TEXT)")
    cur.execute(
        "CREATE TABLE products (product_id INTEGER PRIMARY KEY, name TEXT, category_id INTEGER)"
    )
    cur.execute(
        """CREATE TABLE orders (
               order_id TEXT PRIMARY KEY, order_date TEXT, product TEXT,
               category TEXT, province TEXT, qty INTEGER, price REAL, amount REAL)"""
    )

    cats = sorted(df["品类"].dropna().unique())
    cat_id = {name: i + 1 for i, name in enumerate(cats)}
    for name, cid in cat_id.items():
        cur.execute("INSERT INTO categories VALUES (?,?)", (cid, name))

    seen = set()
    pid = 0
    for _, r in df.iterrows():
        key = (r["商品名"], r["品类"])
        if key not in seen:
            seen.add(key)
            pid += 1
            cur.execute("INSERT INTO products VALUES (?,?,?)", (pid, key[0], cat_id[key[1]]))
        cur.execute(
            "INSERT OR REPLACE INTO orders VALUES (?,?,?,?,?,?,?,?)",
            (
                r["订单号"], r["日期"], r["商品名"], r["品类"], r["省份"],
                int(r["数量"]), float(r["单价"]),
                float(r["销售额"]) if pd.notna(r["销售额"]) else 0.0,
            ),
        )
    conn.commit()
    # 统计各表行数，供演示与报告取证
    counts = {t: cur.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
              for t in ("categories", "products", "orders")}
    conn.close()

    print(f"[数据组] load_data 完成：读取 {len(df)} 行；"
          f"categories={counts['categories']}, products={counts['products']}, orders={counts['orders']}")
    return df


def clean_data(df):
    """数据组-2：处理缺失值与异常值，重算销售额。"""
    before = len(df)
    df = df.copy()
    df["销售额"] = pd.to_numeric(df["销售额"], errors="coerce")
    df["数量"] = pd.to_numeric(df["数量"], errors="coerce")
    df["省份"] = df["省份"].fillna("未知")

    # 缺失销售额用 单价×数量 补齐（比直接删掉整行保留更多信息）
    fill = (df["单价"] * df["数量"]).round(2)
    df["销售额"] = df["销售额"].fillna(fill)
    # 剔除数量为负的异常记录
    df = df[df["数量"] > 0].reset_index(drop=True)
    df["销售额"] = (df["单价"] * df["数量"]).round(2)

    print(f"[数据组] clean_data 完成：清洗前 {before} 行，清洗后 {len(df)} 行，"
          f"剔除异常 {before - len(df)} 行")
    return df


# =====================================================================
# 分析组
# =====================================================================
def sales_trend(df):
    """分析组-1：按月统计销售额与订单量，输出趋势图（图1）。"""
    t = df.copy()
    # 日期是 2025-01-01 这种格式，取前 7 位就是 2025-01，正好用来按月分组
    t["月份"] = t["日期"].str[:7]
    monthly = t.groupby("月份").agg(
        销售额=("销售额", "sum"), 订单数=("订单号", "count")
    ).reset_index()

    plt.figure(figsize=(10, 5))
    plt.plot(monthly["月份"], monthly["销售额"], marker="o", color="#2b6cb0", label="销售额")
    plt.title("月度销售额趋势")
    plt.xlabel("月份")
    plt.ylabel("销售额（元）")
    plt.grid(alpha=0.3)
    plt.legend()
    plt.tight_layout()
    path = os.path.join(OUT_DIR, "图1_月度销售趋势.png")
    plt.savefig(path, dpi=120)
    plt.close()
    print(f"[分析组] sales_trend 完成：{len(monthly)} 个月 -> {path}")
    return monthly


def region_rank(df):
    """分析组-2：按省份统计销售额排名 Top10，输出柱状图（图2）。"""
    region = df.groupby("省份")["销售额"].sum().sort_values(ascending=False).head(10)

    plt.figure(figsize=(10, 5))
    region.plot(kind="bar", color="#38a169")
    plt.title("各地区销售额 Top10")
    plt.xlabel("省份")
    plt.ylabel("销售额（元）")
    plt.tight_layout()
    path = os.path.join(OUT_DIR, "图2_地区销售排名.png")
    plt.savefig(path, dpi=120)
    plt.close()
    print(f"[分析组] region_rank 完成：{len(region)} 个地区 -> {path}")
    return region


def category_share(df):
    """分析组-3：按品类统计销售额占比，输出饼图（图3）。"""
    share = df.groupby("品类")["销售额"].sum()

    plt.figure(figsize=(7, 7))
    plt.pie(share, labels=share.index, autopct="%1.1f%%", startangle=90)
    plt.title("各品类销售额占比")
    plt.tight_layout()
    path = os.path.join(OUT_DIR, "图3_品类销售占比.png")
    plt.savefig(path, dpi=120)
    plt.close()
    print(f"[分析组] category_share 完成：{len(share)} 个品类 -> {path}")
    return share


# =====================================================================
# 输出组
# =====================================================================
def export_result(df, monthly, region, share):
    """输出组：导出分析结果到 CSV，并绘制散点图（图4）。"""
    # 1) 汇总结果导出
    summary_path = os.path.join(OUT_DIR, "分析结果汇总.csv")
    # utf-8-sig 带 BOM，这样用 Excel 打开中文不会乱码
    with open(summary_path, "w", newline="", encoding="utf-8-sig") as f:
        f.write("=== 月度销售统计 ===\n")
        monthly.to_csv(f, index=False)
        f.write("\n=== 地区销售 Top10 ===\n")
        region.to_csv(f)
        f.write("\n=== 品类销售占比 ===\n")
        share.to_csv(f)

    # 2) 散点图：数量 vs 销售额，观察二者关系
    plt.figure(figsize=(8, 5))
    plt.scatter(df["数量"], df["销售额"], alpha=0.4, color="#dd6b20")
    plt.title("订单数量与销售额关系（散点图）")
    plt.xlabel("数量")
    plt.ylabel("销售额（元）")
    plt.grid(alpha=0.3)
    plt.tight_layout()
    scatter_path = os.path.join(OUT_DIR, "图4_数量与销售额散点.png")
    plt.savefig(scatter_path, dpi=120)
    plt.close()

    print(f"[输出组] export_result 完成：{summary_path}、{scatter_path}")


# =====================================================================
# 主流程：把 6 个函数串起来，一键跑完全部分析
# =====================================================================
def main():
    print("=" * 56)
    print("        电商销售数据分析与可视化系统")
    print("=" * 56)
    generate_sample_data()          # 首次运行生成样例数据

    df = load_data()                # 数据组
    df = clean_data(df)             # 数据组
    monthly = sales_trend(df)       # 分析组
    region = region_rank(df)        # 分析组
    share = category_share(df)      # 分析组
    export_result(df, monthly, region, share)   # 输出组

    print("-" * 56)
    print(f"全部完成！总销售额：{df['销售额'].sum():.2f} 元，"
          f"订单数：{len(df)} 条")
    print(f"图表与结果已保存到：{OUT_DIR}")


if __name__ == "__main__":
    main()
