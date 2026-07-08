import pandas as pd

def load_file(file):

    filename = file.name.lower()

    if filename.endswith(".csv"):
        df = pd.read_csv(file)

    elif filename.endswith(".xlsx"):
        df = pd.read_excel(file)

    elif filename.endswith(".json"):
        df = pd.read_json(file)

    elif filename.endswith(".txt"):
        df = pd.read_csv(file, delimiter="\t")

    else:
        raise ValueError("Unsupported file format")

    return df