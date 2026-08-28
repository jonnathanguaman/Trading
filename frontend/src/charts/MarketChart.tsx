import { createChart, type IChartApi } from "lightweight-charts";
import { useEffect, useRef } from "react";

export function MarketChart() {
  const element = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!element.current) return;
    const chart: IChartApi = createChart(element.current, {
      height: 360,
      layout: { background: { color: "#101418" }, textColor: "#d8dee9" },
      grid: { vertLines: { color: "#1e2730" }, horzLines: { color: "#1e2730" } },
      rightPriceScale: { borderColor: "#33404d" },
      timeScale: { borderColor: "#33404d" }
    });
    const candles = chart.addCandlestickSeries({
      upColor: "#36c28a",
      downColor: "#e45b5b",
      borderVisible: false,
      wickUpColor: "#36c28a",
      wickDownColor: "#e45b5b"
    });
    candles.setData([
      { time: "2026-08-20", open: 21800, high: 21880, low: 21760, close: 21840 },
      { time: "2026-08-21", open: 21840, high: 21910, low: 21820, close: 21890 },
      { time: "2026-08-22", open: 21890, high: 21920, low: 21790, close: 21810 },
      { time: "2026-08-23", open: 21810, high: 21850, low: 21710, close: 21740 }
    ]);
    chart.timeScale().fitContent();
    return () => chart.remove();
  }, []);

  return <div className="chartSurface" ref={element} />;
}
