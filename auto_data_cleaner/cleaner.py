import pandas as pd
import numpy as np


def clean_data(df):

    df = df.copy()

    report = {}

    # ------------------------
    # Standardize column names
    # ------------------------

    df.columns = (
        df.columns
        .str.strip()
        .str.lower()
        .str.replace(" ", "_")
    )

    # ------------------------
    # Remove duplicates
    # ------------------------

    duplicates = df.duplicated().sum()

    df = df.drop_duplicates().reset_index(drop=True)

    report["duplicates_removed"] = int(duplicates)

    # ------------------------
    # Missing values
    # ------------------------

    missing_total = df.isnull().sum().sum()

    report["missing_values_found"] = int(missing_total)

    # Fill missing values

    for col in df.columns:

        if df[col].dtype == "object":

            mode_value = df[col].mode()

            if len(mode_value) > 0:
                df[col] = df[col].fillna(mode_value[0])

        else:

            df[col] = df[col].fillna(df[col].median())

    # ------------------------
    # Fix inconsistent text
    # ------------------------

    object_cols = df.select_dtypes(include="object").columns

    for col in object_cols:

        df[col] = (
            df[col]
            .astype(str)
            .str.strip()
            .str.title()
        )

    # ------------------------
    # Outlier detection (IQR)
    # ------------------------

    numeric_cols = df.select_dtypes(include=np.number).columns

    outliers = 0

    for col in numeric_cols:

        Q1 = df[col].quantile(0.25)
        Q3 = df[col].quantile(0.75)

        IQR = Q3 - Q1

        lower = Q1 - 1.5 * IQR
        upper = Q3 + 1.5 * IQR

        outliers += ((df[col] < lower) | (df[col] > upper)).sum()

        df.loc[:, col] = np.clip(df[col], lower, upper)

    report["outliers_detected"] = int(outliers)

    return df, report