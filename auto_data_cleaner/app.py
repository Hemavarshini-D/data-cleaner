import streamlit as st

from converter import load_file
from cleaner import clean_data
from utils import dataset_statistics, data_quality_score, generate_pdf


st.title("Automatic Data Cleaning & Processing System")

uploaded_file = st.file_uploader(
    "Upload Dataset",
    type=["csv", "xlsx", "json", "txt"]
)

if uploaded_file:

    df = load_file(uploaded_file)

    st.subheader("Original Dataset")

    st.dataframe(df.head())

    if st.button("Run Data Cleaning"):

        clean_df, report = clean_data(df)

        st.subheader("Clean Dataset")

        st.dataframe(clean_df.head())

        st.subheader("Cleaning Report")

        st.write(report)

        # Statistics

        stats = dataset_statistics(clean_df)

        st.subheader("Dataset Statistics")

        st.write("Mean")
        st.write(stats["mean"])

        st.write("Median")
        st.write(stats["median"])

        st.write("Variance")
        st.write(stats["variance"])

        st.write("Missing Percentage")
        st.write(stats["missing_percent"])

        # Quality Score

        quality_score = data_quality_score(clean_df)

        st.subheader("Data Quality Score")

        st.metric("Score", f"{quality_score} / 100")

        # Download cleaned CSV

        csv = clean_df.to_csv(index=False)

        st.download_button(
            "Download Clean CSV",
            csv,
            "clean_dataset.csv",
            "text/csv"
        )

        # Generate PDF

        pdf_file = generate_pdf(report, stats, quality_score)

        with open(pdf_file, "rb") as f:

            st.download_button(
                "Download PDF Report",
                f,
                "data_report.pdf"
            )