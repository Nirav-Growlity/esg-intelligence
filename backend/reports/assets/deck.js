// Draws the deck's charts with ECharts' SVG renderer, then tells Gotenberg the page is ready.
(function () {
  "use strict";
  var FONT = "Poppins, 'Segoe UI', sans-serif";
  var specs = JSON.parse(document.getElementById("deck-charts").textContent);

  function axisNumber(value) {
    return Number(value).toLocaleString("en-US", { maximumFractionDigits: 1 });
  }

  function valueAxis(show) {
    return {
      type: "value",
      show: show,
      axisLabel: { formatter: axisNumber, color: "#94A3B8", fontSize: 12, fontFamily: FONT },
      splitLine: { lineStyle: { color: "#E2E8F0", type: [4, 4] } },
    };
  }

  function bars(spec, horizontal) {
    var data = spec.values.map(function (value, index) {
      return {
        value: Number(value),
        itemStyle: {
          color: spec.colors[index] || spec.colors[0],
          borderRadius: horizontal ? [0, 4, 4, 0] : [4, 4, 0, 0],
        },
      };
    });
    var category = {
      type: "category",
      data: spec.labels,
      axisTick: { show: false },
      axisLine: { lineStyle: { color: "#CBD5E1", width: 2 } },
      axisLabel: { color: horizontal ? "#334155" : "#475569", fontSize: 12, fontWeight: 600, fontFamily: FONT, interval: 0 },
    };
    if (horizontal) category.inverse = true;
    return {
      animation: false,
      grid: horizontal
        ? { top: 20, right: 90, bottom: 40, left: 160 }
        : { top: 40, right: 30, bottom: 60, left: 70 },
      xAxis: horizontal ? valueAxis(false) : category,
      yAxis: horizontal ? category : valueAxis(true),
      series: [
        {
          type: "bar",
          data: data,
          barMaxWidth: horizontal ? 30 : 70,
          label: {
            show: true,
            position: horizontal ? "right" : "top",
            formatter: function (p) { return spec.valueLabels[p.dataIndex]; },
            color: "#151515",
            fontSize: 12,
            fontWeight: 700,
            fontFamily: FONT,
          },
        },
      ],
    };
  }

  function grouped(spec) {
    return {
      animation: false,
      legend: { top: 8, left: 95, itemWidth: 14, itemHeight: 14, textStyle: { color: "#151515", fontSize: 12, fontWeight: 600, fontFamily: FONT } },
      grid: { top: 50, right: 30, bottom: 60, left: 75 },
      xAxis: {
        type: "category",
        data: spec.labels,
        axisTick: { show: false },
        axisLine: { lineStyle: { color: "#CBD5E1", width: 2 } },
        axisLabel: { color: "#334155", fontSize: 13, fontWeight: 600, fontFamily: FONT },
      },
      yAxis: valueAxis(true),
      series: spec.series.map(function (s) {
        return {
          type: "bar",
          name: s.name,
          barMaxWidth: 28,
          itemStyle: { color: s.color, borderRadius: [3, 3, 0, 0] },
          data: s.values.map(Number),
          label: {
            show: true,
            position: "top",
            formatter: function (p) { return s.valueLabels[p.dataIndex]; },
            color: "#151515",
            fontSize: 10,
            fontWeight: 700,
            fontFamily: FONT,
          },
        };
      }),
    };
  }

  specs.forEach(function (spec) {
    var element = document.getElementById(spec.id);
    if (!element) return;
    element.style.width = spec.width + "px";
    element.style.height = spec.height + "px";
    var chart = echarts.init(element, null, { renderer: "svg", width: spec.width, height: spec.height });
    var option = spec.type === "grouped" ? grouped(spec) : bars(spec, spec.type === "hbar");
    chart.setOption(option);
  });
  window.reportReady = true;
})();
