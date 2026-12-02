"""Render Bitext exploration and model comparison charts from the training report."""

import argparse
import json
from pathlib import Path

from reportlab.graphics import renderSVG
from reportlab.graphics.charts.barcharts import HorizontalBarChart
from reportlab.graphics.shapes import Drawing, String
from reportlab.lib.colors import HexColor


def chart(path: Path, title: str, labels: list[str], values: list[float], maximum: float) -> None:
    height = 96 + 30 * len(labels)
    drawing = Drawing(700, height)
    drawing.add(String(22, height - 27, title, fontName="Helvetica-Bold", fontSize=14,
                       fillColor=HexColor("#193147")))
    plot = HorizontalBarChart()
    plot.x, plot.y, plot.width, plot.height = 180, 42, 482, height - 91
    plot.data = [list(reversed(values))]
    plot.categoryAxis.categoryNames = list(reversed(labels))
    plot.valueAxis.valueMin = 0
    plot.valueAxis.valueMax = maximum
    plot.valueAxis.valueStep = maximum / 5
    plot.bars[0].fillColor = HexColor("#137C80")
    plot.bars[0].strokeColor = None
    drawing.add(plot)
    renderSVG.drawToFile(drawing, str(path))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=Path("data/models/classification/manifest.json"))
    parser.add_argument("--output", type=Path, default=Path("evaluation"))
    args = parser.parse_args()
    report = json.loads(args.manifest.read_text(encoding="utf-8"))
    args.output.mkdir(parents=True, exist_ok=True)
    counts = report["exploration"]["category_counts"]
    chart(args.output / "bitext-categories.svg", "Bitext - nombre de demandes par catégorie",
          list(counts), list(counts.values()), 6000)
    comparison = [
        (f"{target} / {model}", stats["macro"]["f1-score"])
        for target, details in report["models"].items()
        for model, stats in details["validation"].items()
    ]
    chart(args.output / "bitext-validation.svg", "Classification - F1 macro sur validation",
          [label for label, _ in comparison], [value for _, value in comparison], 1.0)
