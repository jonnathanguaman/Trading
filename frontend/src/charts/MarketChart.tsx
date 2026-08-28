import { createChart, type IChartApi, type Time } from "lightweight-charts";
import { useEffect, useRef } from "react";
import type { Candle, Setup } from "../types/domain";

interface Props {
  candles: Candle[];
  setups: Setup[];
}

function toChartTime(timestamp: string): Time {
  return Math.floor(new Date(timestamp).getTime() / 1000) as Time;
}

export function MarketChart({ candles, setups }: Props) {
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
    const candleSeries = chart.addCandlestickSeries({
      upColor: "#36c28a",
      downColor: "#e45b5b",
      borderVisible: false,
      wickUpColor: "#36c28a",
      wickDownColor: "#e45b5b"
    });
    const fallback = [
      { time: "2026-08-20" as Time, open: 21800, high: 21880, low: 21760, close: 21840 },
      { time: "2026-08-21" as Time, open: 21840, high: 21910, low: 21820, close: 21890 },
      { time: "2026-08-22" as Time, open: 21890, high: 21920, low: 21790, close: 21810 },
      { time: "2026-08-23" as Time, open: 21810, high: 21850, low: 21710, close: 21740 }
    ];
    const chartCandles = candles.map((candle) => ({
      time: toChartTime(candle.timestamp),
      open: candle.open,
      high: candle.high,
      low: candle.low,
      close: candle.close
    }));
    candleSeries.setData(chartCandles.length ? chartCandles : fallback);
    candleSeries.setMarkers(
      setups.map((setup) => ({
        time: toChartTime(setup.created_at),
        position: setup.direction === "LONG" ? "belowBar" : "aboveBar",
        color: setup.direction === "LONG" ? "#36c28a" : "#e45b5b",
        shape: setup.direction === "LONG" ? "arrowUp" : "arrowDown",
        text: `${setup.direction} ${setup.score}`
      }))
    );
    for (const setup of setups.slice(-5)) {
      candleSeries.createPriceLine({
        price: setup.entry,
        color: "#9fb7ff",
        lineWidth: 1,
        lineStyle: 2,
        axisLabelVisible: true,
        title: "Entry"
      });
      candleSeries.createPriceLine({
        price: setup.stop,
        color: "#e45b5b",
        lineWidth: 1,
        lineStyle: 1,
        axisLabelVisible: true,
        title: "SL"
      });
      if (setup.targets[1]) {
        candleSeries.createPriceLine({
          price: setup.targets[1],
          color: "#36c28a",
          lineWidth: 1,
          lineStyle: 1,
          axisLabelVisible: true,
          title: "TP2"
        });
      }
    }
    chart.timeScale().fitContent();
    return () => chart.remove();
  }, [candles, setups]);

  return <div className="chartSurface" ref={element} />;
}
