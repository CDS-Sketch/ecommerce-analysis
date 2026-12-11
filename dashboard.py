# -*- coding: utf-8 -*-
"""
交互式销售仪表盘（第 3 周新增功能）
=========================================================
在原有静态图表的基础上，额外生成一个可以在浏览器里"点选筛选"的网页：
  - 顶部 4 个指标卡：总销售额 / 订单数 / 平均客单价 / 覆盖地区数
  - 三个下拉筛选：省份、品类、月份（选"全部"表示不筛选）
  - 四张联动图表：月度销售趋势、中国地图（各省销售额分布）、地区销售排名、品类销售占比
  - 底部明细表：当前筛选结果的前若干条订单

技术要点：
  1. 数据仍然来自 main.py 的 load_data() / clean_data()，不另起一套数据源；
  2. 把清洗后的 DataFrame 转成 JSON 直接嵌进 HTML，网页打开后不再依赖 Python；
  3. echarts.min.js 和中国地图 china.json 都内嵌进同一个 HTML 文件，断网、双击都能用；
  4. 筛选联动由页面里的一小段 JavaScript 完成：选中条件 -> 过滤数据 -> 重算指标 -> 重绘图表。

运行方式：python dashboard.py
生成结果：output/交互式销售仪表盘.html（双击用浏览器打开）
"""

import os
import json

import pandas as pd

# 复用主程序里的数据组函数，保证仪表盘和静态分析用同一份数据
from main import BASE_DIR, OUT_DIR, load_data, clean_data

# echarts 库文件（第 3 周下载到本地，用于内嵌，保证离线可用）
ECHARTS_JS = os.path.join(BASE_DIR, "echarts.min.js")
CHINA_JSON = os.path.join(BASE_DIR, "china.json")
HTML_PATH = os.path.join(OUT_DIR, "交互式销售仪表盘.html")


def prepare_data(df):
    """把清洗后的 DataFrame 转成前端需要的记录列表（每条订单一个字典）。"""
    d = df.copy()
    d["月份"] = d["日期"].str[:7]
    # 金额保留两位，避免 JSON 里出现一长串小数
    d["销售额"] = d["销售额"].round(2)
    records = d[["订单号", "日期", "月份", "商品名", "品类", "省份", "数量", "单价", "销售额"]].to_dict("records")
    return records


def build_html(records, echarts_js, china_geo):
    """把数据、echarts 库和中国地图拼成一个完整的、可离线打开的 HTML 页面。"""
    # json.dumps 时确保中文不被转义成 \uXXXX，前端读起来就是正常汉字
    data_json = json.dumps(records, ensure_ascii=False)

    def options(items):
        return "".join('<option value="' + str(v) + '">' + str(v) + '</option>' for v in items)

    provinces = sorted({r["省份"] for r in records if r["省份"]})
    categories = sorted({r["品类"] for r in records if r["品类"]})
    months = sorted({r["月份"] for r in records if r["月份"]})

    # 用占位符替换，避免 CSS/JS 里的大量花括号与字符串格式化冲突
    html = HTML_TEMPLATE
    html = html.replace("/*__ECHARTS__*/", echarts_js)
    html = html.replace("/*__CHINA__*/", china_geo)
    html = html.replace("/*__DATA__*/", data_json)
    html = html.replace("<!--PROVINCES-->", options(provinces))
    html = html.replace("<!--CATEGORIES-->", options(categories))
    html = html.replace("<!--MONTHS-->", options(months))
    return html


def main():
    print("=" * 56)
    print("        第 3 周：生成交互式销售仪表盘")
    print("=" * 56)

    for path in (ECHARTS_JS, CHINA_JSON):
        if not os.path.exists(path):
            raise FileNotFoundError(
                "缺少文件：" + path + "\n请把 echarts.min.js 和 china.json 放在项目根目录再运行。"
            )

    df = clean_data(load_data())          # 数据组：复用主程序，先清洗
    records = prepare_data(df)

    with open(ECHARTS_JS, "r", encoding="utf-8") as f:
        echarts_js = f.read()
    with open(CHINA_JSON, "r", encoding="utf-8") as f:
        china_geo = f.read()

    html = build_html(records, echarts_js, china_geo)
    with open(HTML_PATH, "w", encoding="utf-8") as f:
        f.write(html)

    print("[仪表盘] 共载入 %d 条订单记录" % len(records))
    print("[仪表盘] 已生成：" + HTML_PATH)
    print("[仪表盘] 双击该 HTML 文件即可在浏览器中筛选查看（无需联网）")


# ---------------------------------------------------------------------
# HTML 模板：占位符由 build_html() 用真实内容替换
# 页面逻辑：readData() 根据三个下拉框过滤 -> render() 更新指标卡和图表
# ---------------------------------------------------------------------
HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>电商销售数据交互式仪表盘</title>
<style>
  body { font-family: "Microsoft YaHei", sans-serif; margin: 0; background: #f4f6f9; color: #2d3748; }
  header { background: #2b6cb0; color: #fff; padding: 18px 28px; }
  header h1 { margin: 0; font-size: 22px; }
  header p { margin: 6px 0 0; font-size: 13px; opacity: .85; }
  .wrap { padding: 20px 28px; max-width: 1200px; margin: 0 auto; }
  .filters { display: flex; gap: 18px; flex-wrap: wrap; background: #fff; padding: 16px 20px;
             border-radius: 10px; box-shadow: 0 1px 4px rgba(0,0,0,.06); }
  .filters label { font-size: 13px; }
  select { margin-left: 6px; padding: 5px 10px; border: 1px solid #cbd5e0; border-radius: 6px; font-size: 13px; }
  button { padding: 6px 16px; background: #2b6cb0; color: #fff; border: none;
           border-radius: 6px; font-size: 13px; cursor: pointer; }
  .kpis { display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin: 18px 0; }
  .kpi { background: #fff; padding: 18px; border-radius: 10px; text-align: center;
         box-shadow: 0 1px 4px rgba(0,0,0,.06); }
  .kpi .v { font-size: 24px; font-weight: bold; color: #2b6cb0; }
  .kpi .t { font-size: 13px; color: #718096; margin-top: 6px; }
  .charts { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
  .chart-card { background: #fff; padding: 14px; border-radius: 10px; box-shadow: 0 1px 4px rgba(0,0,0,.06); }
  .chart-card.wide { grid-column: 1 / -1; }
  .chart { width: 100%; height: 320px; }
  .chart.map { height: 460px; }
  table { width: 100%; border-collapse: collapse; background: #fff; font-size: 12px; }
  th, td { border: 1px solid #e2e8f0; padding: 7px 9px; text-align: center; }
  th { background: #edf2f7; }
  .section-title { margin: 24px 0 10px; font-size: 16px; font-weight: bold; }
  .note { font-size: 12px; color: #718096; margin-top: 8px; }
</style>
<script>/*__ECHARTS__*/</script>
</head>
<body>
<header>
  <h1>电商销售数据交互式仪表盘</h1>
  <p>计算机系统综合开发实训 · 第 3 周新增功能 · 选择筛选条件，所有指标与图表实时联动</p>
</header>
<div class="wrap">
  <div class="filters">
    <label>省份 <select id="fProvince"><option value="__ALL__">全部</option><!--PROVINCES--></select></label>
    <label>品类 <select id="fCategory"><option value="__ALL__">全部</option><!--CATEGORIES--></select></label>
    <label>月份 <select id="fMonth"><option value="__ALL__">全部</option><!--MONTHS--></select></label>
    <button onclick="render()">应用筛选</button>
  </div>

  <div class="kpis">
    <div class="kpi"><div class="v" id="kpiAmount">0</div><div class="t">总销售额（元）</div></div>
    <div class="kpi"><div class="v" id="kpiOrders">0</div><div class="t">订单数</div></div>
    <div class="kpi"><div class="v" id="kpiAvg">0</div><div class="t">平均订单金额（元）</div></div>
    <div class="kpi"><div class="v" id="kpiProv">0</div><div class="t">覆盖地区数</div></div>
  </div>

  <div class="charts">
    <div class="chart-card wide"><div id="chartTrend" class="chart"></div></div>
    <div class="chart-card wide"><div id="chartMap" class="chart map"></div></div>
    <div class="chart-card"><div id="chartRegion" class="chart"></div></div>
    <div class="chart-card"><div id="chartCategory" class="chart"></div></div>
  </div>

  <div class="section-title">当前筛选结果（明细前 20 条）</div>
  <table id="detailTable">
    <thead><tr><th>订单号</th><th>日期</th><th>商品名</th><th>品类</th><th>省份</th><th>数量</th><th>销售额</th></tr></thead>
    <tbody></tbody>
  </table>
  <div class="note">数据来源：data/orders.csv（600 条，清洗后 599 条）。三个下拉框均选"全部"即为完整数据。</div>
</div>

<script>
// 数据由 Python 在生成页面时嵌入，浏览器端不再请求任何外部文件
var DATA = /*__DATA__*/;

// 注册中国地图（geoJSON 由 Python 内嵌，名称与数据里的"广东省"等一致）
echarts.registerMap('china', /*__CHINA__*/);

// 初始化四个 echarts 实例
var cTrend = echarts.init(document.getElementById('chartTrend'));
var cMap = echarts.init(document.getElementById('chartMap'));
var cRegion = echarts.init(document.getElementById('chartRegion'));
var cCategory = echarts.init(document.getElementById('chartCategory'));

// 把数组按某个字段分组求和，返回 [[名称, 数值], ...] 的降序列表
function groupSum(rows, field) {
  var m = {};
  rows.forEach(function(r) { m[r[field]] = (m[r[field]] || 0) + r['销售额']; });
  return Object.keys(m).map(function(k) { return [k, Math.round(m[k] * 100) / 100]; })
            .sort(function(a, b) { return b[1] - a[1]; });
}

// 核心：根据三个下拉框的当前值过滤数据
function readData() {
  var p = document.getElementById('fProvince').value;
  var c = document.getElementById('fCategory').value;
  var m = document.getElementById('fMonth').value;
  return DATA.filter(function(r) {
    return (p === '__ALL__' || r['省份'] === p)
        && (c === '__ALL__' || r['品类'] === c)
        && (m === '__ALL__' || r['月份'] === m);
  });
}

// 更新顶部 4 个指标卡
function renderKpis(rows) {
  var amount = rows.reduce(function(s, r) { return s + r['销售额']; }, 0);
  var provinces = {};
  rows.forEach(function(r) { provinces[r['省份']] = 1; });
  document.getElementById('kpiAmount').textContent = amount.toFixed(2);
  document.getElementById('kpiOrders').textContent = rows.length;
  document.getElementById('kpiAvg').textContent = rows.length ? (amount / rows.length).toFixed(2) : '0';
  document.getElementById('kpiProv').textContent = Object.keys(provinces).length;
}

// 月度趋势折线图
function renderTrend(rows) {
  var m = {};
  rows.forEach(function(r) { m[r['月份']] = (m[r['月份']] || 0) + r['销售额']; });
  var months = Object.keys(m).sort();
  cTrend.setOption({
    title: { text: '月度销售趋势', left: 'center' },
    tooltip: { trigger: 'axis' },
    xAxis: { type: 'category', data: months },
    yAxis: { type: 'value', name: '销售额（元）' },
    series: [{ name: '销售额', type: 'line', smooth: true, symbolSize: 7,
               data: months.map(function(k) { return Math.round(m[k] * 100) / 100; }),
               itemStyle: { color: '#2b6cb0' } }]
  }, true);
}

// 中国地图：按省份给销售额上色，颜色越深销售额越高
function renderMap(rows) {
  var list = groupSum(rows, '省份').map(function(x) { return {name: x[0], value: x[1]}; });
  var max = list.reduce(function(m, x) { return Math.max(m, x.value); }, 0);
  cMap.setOption({
    title: { text: '各省份销售额分布', left: 'center' },
    tooltip: { trigger: 'item', formatter: '{b}<br/>销售额：{c} 元' },
    visualMap: {
      min: 0, max: max || 1, left: 'left', bottom: '10%',
      text: ['高', '低'], calculable: true,
      inRange: { color: ['#e0f2fe', '#2b6cb0'] }
    },
    series: [{
      name: '销售额', type: 'map', map: 'china', roam: false,
      label: { show: true, fontSize: 9 },
      emphasis: { label: { show: true, fontWeight: 'bold' } },
      data: list
    }]
  }, true);
}

// 地区排名柱状图
function renderRegion(rows) {
  var list = groupSum(rows, '省份').slice(0, 10).reverse();
  cRegion.setOption({
    title: { text: '地区销售额 Top10', left: 'center' },
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    xAxis: { type: 'value', name: '销售额（元）' },
    yAxis: { type: 'category', data: list.map(function(x) { return x[0]; }) },
    series: [{ name: '销售额', type: 'bar', data: list.map(function(x) { return x[1]; }),
               itemStyle: { color: '#38a169' } }]
  }, true);
}

// 品类占比饼图
function renderCategory(rows) {
  var list = groupSum(rows, '品类').map(function(x) { return {name: x[0], value: x[1]}; });
  cCategory.setOption({
    title: { text: '品类销售占比', left: 'center' },
    tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
    series: [{ name: '销售额', type: 'pie', radius: '60%', data: list,
               label: { formatter: '{b} {d}%' } }]
  }, true);
}

// 明细表格（前 20 条）
function renderTable(rows) {
  var body = document.querySelector('#detailTable tbody');
  body.innerHTML = rows.slice(0, 20).map(function(r) {
    return '<tr><td>' + r['订单号'] + '</td><td>' + r['日期'] + '</td><td>' + r['商品名'] +
           '</td><td>' + r['品类'] + '</td><td>' + r['省份'] + '</td><td>' + r['数量'] +
           '</td><td>' + r['销售额'] + '</td></tr>';
  }).join('');
}

// 总入口：筛选 -> 更新所有内容
function render() {
  var rows = readData();
  renderKpis(rows);
  renderTrend(rows);
  renderMap(rows);
  renderRegion(rows);
  renderCategory(rows);
  renderTable(rows);
}

// 下拉框一变就立即刷新，不必点按钮
['fProvince', 'fCategory', 'fMonth'].forEach(function(id) {
  document.getElementById(id).addEventListener('change', render);
});
// 页面打开先渲染一次完整数据
render();
</script>
</body>
</html>
"""

if __name__ == "__main__":
    main()
