import pandas as pd
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas


def dataset_statistics(df):

    stats = {}

    stats["mean"] = df.mean(numeric_only=True)

    stats["median"] = df.median(numeric_only=True)

    stats["variance"] = df.var(numeric_only=True)

    stats["missing_percent"] = (
        df.isnull().sum() / len(df)
    ) * 100

    return stats


def data_quality_score(df):

    total_cells = df.shape[0] * df.shape[1]

    missing = df.isnull().sum().sum()

    duplicates = df.duplicated().sum()

    score = 100 - ((missing + duplicates) / total_cells) * 100

    return round(score, 2)


def generate_pdf(report, stats, quality_score):

    filename = "data_report.pdf"

    c = canvas.Canvas(filename, pagesize=letter)

    y = 750

    c.drawString(50, y, "AUTOMATIC DATA CLEANING REPORT")

    y -= 40

    c.drawString(50, y, f"Data Quality Score: {quality_score}")

    y -= 40

    c.drawString(50, y, "Cleaning Report")

    y -= 20

    for key, value in report.items():

        c.drawString(60, y, f"{key} : {value}")

        y -= 20

    y -= 30

    c.drawString(50, y, "Statistics")

    y -= 20

    for col in stats["mean"].index:

        line = (
            f"{col} | "
            f"Mean: {stats['mean'][col]:.2f} | "
            f"Median: {stats['median'][col]:.2f} | "
            f"Variance: {stats['variance'][col]:.2f}"
        )

        c.drawString(60, y, line)

        y -= 20

        if y < 100:
            c.showPage()
            y = 750

    c.save()

    return filename