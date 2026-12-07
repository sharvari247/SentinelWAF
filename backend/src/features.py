"""Step 1.2: request feature pipeline.

Builds request text from method, path+query and body, plus engineered
numeric features. The transformer is fitted on training data only.
"""

import re
from urllib.parse import unquote

import joblib
import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix, hstack
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import StandardScaler


# Request-time fields only. Response fields must never be model inputs.
REQUEST_COLUMNS = [
    "request_http_method",    # HTTP method
    "request_http_request",   # path and query string
    "request_body",           # request body
]


def safe_text(value) -> str:
    """Convert missing or non-string values into safe text."""
    if pd.isna(value):
        return ""
    return str(value)


def build_request_text(row: pd.Series) -> str:
    """Combine method, path+query and body into one text representation."""
    parts = [safe_text(row.get(column, "")) for column in REQUEST_COLUMNS]
    return " ".join(part for part in parts if part)


def extract_engineered_features(text: str) -> dict:
    """Extract lightweight numeric features from an HTTP request text."""
    text = safe_text(text)
    lower_text = text.lower()

    decoded_text = unquote(text, errors="replace")

    length = len(text)
    unique_chars = len(set(text))

    return {
        "request_length": length,
        "unique_character_ratio": unique_chars / max(length, 1),
        "digit_ratio": sum(char.isdigit() for char in text) / max(length, 1),
        "special_character_ratio": sum(
            not char.isalnum() and not char.isspace()
            for char in text
        ) / max(length, 1),
        "single_quote_count": text.count("'"),
        "double_quote_count": text.count('"'),
        "semicolon_count": text.count(";"),
        "equals_count": text.count("="),
        "parenthesis_count": text.count("(") + text.count(")"),
        "url_encoded_percent_count": text.count("%"),
        "url_decode_length_delta": len(decoded_text) - length,
        "sql_keyword_select": len(re.findall(r"\bselect\b", lower_text)),
        "sql_keyword_union": len(re.findall(r"\bunion\b", lower_text)),
        "sql_keyword_or": len(re.findall(r"\bor\b", lower_text)),
        "sql_keyword_insert": len(re.findall(r"\binsert\b", lower_text)),
        "sql_keyword_drop": len(re.findall(r"\bdrop\b", lower_text)),
        "shell_separator_count": text.count("|") + text.count("&&"),
        "path_traversal_marker_count": lower_text.count("../")
        + lower_text.count("..\\"),
        "control_character_count": sum(
            ord(char) < 32 and char not in "\t\n\r"
            for char in text
        ),
    }


def build_feature_frame(requests: pd.Series) -> pd.DataFrame:
    """Build the numeric feature matrix for a collection of request texts."""
    features = [extract_engineered_features(text) for text in requests]
    return pd.DataFrame(features, index=requests.index)


class RequestFeatureTransformer(BaseEstimator, TransformerMixin):
    """Request text -> sparse TF-IDF (character n-grams) + scaled engineered features.

    Input to fit/transform is a DataFrame with REQUEST_COLUMNS.
    """

    def __init__(self, max_text_features: int = 20000, ngram_min: int = 3, ngram_max: int = 5):
        self.max_text_features = max_text_features
        self.ngram_min = ngram_min
        self.ngram_max = ngram_max

    def _texts(self, X: pd.DataFrame) -> pd.Series:
        return X.apply(build_request_text, axis=1)

    def fit(self, X: pd.DataFrame, y=None):
        texts = self._texts(X)
        self.tfidf_ = TfidfVectorizer(
            analyzer="char_wb",
            ngram_range=(self.ngram_min, self.ngram_max),
            max_features=self.max_text_features,
            min_df=5,
            sublinear_tf=True,
            lowercase=True,
            dtype=np.float32,
        )
        self.tfidf_.fit(texts)

        numeric = build_feature_frame(texts)
        self.numeric_columns_ = list(numeric.columns)
        self.scaler_ = StandardScaler()
        self.scaler_.fit(numeric.to_numpy(dtype=np.float64))
        return self

    def transform(self, X: pd.DataFrame):
        texts = self._texts(X)
        text_matrix = self.tfidf_.transform(texts)
        numeric = build_feature_frame(texts)[self.numeric_columns_]
        scaled = self.scaler_.transform(numeric.to_numpy(dtype=np.float64))
        return hstack([text_matrix, csr_matrix(scaled.astype(np.float32))]).tocsr()

    def get_feature_names_out_count(self) -> int:
        return len(self.tfidf_.vocabulary_) + len(self.numeric_columns_)


def save_transformer(transformer: RequestFeatureTransformer, path) -> None:
    joblib.dump(transformer, path)


def load_transformer(path) -> RequestFeatureTransformer:
    return joblib.load(path)
