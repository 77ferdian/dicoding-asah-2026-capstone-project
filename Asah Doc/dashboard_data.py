
from pathlib import Path
import pandas as pd


DATASET_FILES = {
    "historical_reviews": "historical_reviews.csv",
    "business_summary": "business_summary.csv",
    "yearly_aggregation": "yearly_aggregation.csv",
    "monthly_aggregation": "monthly_aggregation.csv",
    "daily_aggregation": "daily_aggregation.csv",
    "aspect_summary": "aspect_summary.csv",
    "yearly_sentiment": "yearly_sentiment.csv",
    "monthly_sentiment": "monthly_sentiment.csv",
    "classification_status": "classification_status.csv",
    "business_comparison": "business_comparison.csv",
    "yearly_comparison": "yearly_comparison.csv",
}


REQUIRED_COLUMNS = {
    "historical_reviews": [
        "placeId",
        "reviewId",
        "business_title",
        "review_text",
        "text_status",
        "review_date",
        "review_year",
        "review_month",
        "stars",
        "has_text",
        "has_absa",
    ],
    "business_summary": [
        "business_title",
        "total_reviews",
        "reviews_with_text",
        "reviews_without_text",
        "reviews_with_absa",
        "average_stars",
    ],
    "yearly_aggregation": [
        "business_title",
        "review_year",
        "total_reviews",
        "reviews_with_text",
        "reviews_without_text",
        "reviews_with_absa",
        "average_stars",
    ],
    "monthly_aggregation": [
        "business_title",
        "review_year",
        "review_month",
        "year_month",
        "total_reviews",
        "reviews_with_text",
        "reviews_without_text",
        "reviews_with_absa",
        "average_stars",
    ],
    "daily_aggregation": [
        "business_title",
        "review_year",
        "review_month",
        "review_day",
        "year_month",
        "review_date_key",
        "total_reviews",
        "reviews_with_text",
        "reviews_without_text",
        "reviews_with_absa",
        "average_stars",
    ],
    "aspect_summary": [
        "aspect",
        "total_reviews",
        "mentioned_reviews",
        "not_mentioned_reviews",
        "positive_reviews",
        "negative_reviews",
        "unclassified_reviews",
        "average_teacher_confidence",
    ],
    "yearly_sentiment": [
        "review_year",
        "aspect",
        "mentioned_reviews",
        "positive_reviews",
        "negative_reviews",
        "unclassified_reviews",
    ],
    "monthly_sentiment": [
        "year_month",
        "aspect",
        "mentioned_reviews",
        "positive_reviews",
        "negative_reviews",
        "unclassified_reviews",
    ],
    "classification_status": [
        "aspect",
        "classification_status",
        "review_count",
    ],
    "business_comparison": [
        "business_title",
        "total_reviews",
        "reviews_with_text",
        "average_stars",
        "business_role",
        "text_coverage_percent",
    ],
    "yearly_comparison": [
        "business_title",
        "review_year",
        "total_reviews",
        "reviews_with_text",
        "average_stars",
        "business_role",
    ],
}


def get_default_data_dir():
    """
    Resolve data directory relative to this module:
    stage_12_10/dashboard_data.py
    dashboard_preparation/dashboard_final_package/data/
    """
    return (
        Path(__file__).resolve().parents[1]
        / "dashboard_final_package"
        / "data"
    )


def load_dashboard_data(data_dir=None):
    """
    Load all dashboard datasets and validate required columns.
    Source CSV files are read-only and are not modified.
    """
    root = Path(data_dir) if data_dir else get_default_data_dir()

    if not root.exists():
        raise FileNotFoundError(
            f"Dashboard data directory not found: {root}"
        )

    datasets = {}

    for dataset_name, filename in DATASET_FILES.items():
        file_path = root / filename

        if not file_path.exists():
            raise FileNotFoundError(
                f"Missing dashboard dataset: {file_path}"
            )

        df = pd.read_csv(file_path, low_memory=False)

        if df.empty:
            raise ValueError(
                f"Dashboard dataset is empty: {filename}"
            )

        required = REQUIRED_COLUMNS[dataset_name]
        missing = [
            column for column in required
            if column not in df.columns
        ]

        if missing:
            raise ValueError(
                f"Schema mismatch in {filename}. "
                f"Missing columns: {missing}"
            )

        datasets[dataset_name] = df

    # Internal parsed date column.
    # Original review_date values remain unchanged.
    reviews = datasets["historical_reviews"].copy()

    reviews["_review_datetime"] = pd.to_datetime(
        reviews["review_date"],
        errors="coerce",
        format="mixed",
        utc=True
    )

    datasets["historical_reviews"] = reviews

    return datasets


def get_filter_options(datasets):
    """
    Generate filter options from the loaded source datasets.
    """
    reviews = datasets["historical_reviews"]
    yearly = datasets["yearly_aggregation"]
    monthly = datasets["monthly_aggregation"]

    return {
        "businesses": sorted(
            reviews["business_title"].dropna().unique().tolist()
        ),
        "years": sorted(
            yearly["review_year"].dropna().astype(int).unique().tolist()
        ),
        "months": sorted(
            monthly["year_month"].dropna().astype(str).unique().tolist()
        ),
        "ratings": sorted(
            reviews["stars"].dropna().astype(int).unique().tolist()
        ),
        "text_statuses": sorted(
            reviews["text_status"].dropna().unique().tolist()
        ),
    }


def filter_reviews(
    reviews,
    business=None,
    year=None,
    year_month=None,
    date_from=None,
    date_to=None,
    ratings=None,
    text_status=None,
):
    """
    Filter historical reviews.

    Parameters accept:
    - business: one business name or a list of names
    - year: one year or a list of years
    - year_month: one YYYY-MM value or a list
    - date_from/date_to: date-like values
    - ratings: one rating or a list
    - text_status: one status or a list
    """
    df = reviews.copy()

    if "_review_datetime" not in df.columns:
        df["_review_datetime"] = pd.to_datetime(
            df["review_date"],
            errors="coerce",
            format="mixed",
            utc=True
        )

    def as_list(value):
        if value is None:
            return None
        if isinstance(value, (list, tuple, set)):
            return list(value)
        return [value]

    businesses = as_list(business)
    years = as_list(year)
    months = as_list(year_month)
    rating_values = as_list(ratings)
    statuses = as_list(text_status)

    if businesses:
        df = df[df["business_title"].isin(businesses)]

    if years:
        df = df[df["review_year"].isin(
            [int(value) for value in years]
        )]

    if months:
        df = df[df["review_date"].notna()].copy()
        month_values = df["_review_datetime"].dt.strftime("%Y-%m")
        df = df[month_values.isin(
            [str(value) for value in months]
        )]

    if date_from is not None:
        start = pd.to_datetime(date_from, utc=True)
        df = df[df["_review_datetime"] >= start]

    if date_to is not None:
        end = pd.to_datetime(date_to, utc=True)

        # Include the entire selected calendar date.
        if len(str(date_to)) <= 10:
            end = end + pd.Timedelta(days=1) - pd.Timedelta(
                nanoseconds=1
            )

        df = df[df["_review_datetime"] <= end]

    if rating_values:
        df = df[df["stars"].isin(
            [int(value) for value in rating_values]
        )]

    if statuses:
        df = df[df["text_status"].isin(statuses)]

    return df.reset_index(drop=True)


def calculate_review_kpis(reviews):
    """
    Calculate descriptive KPIs from the currently filtered reviews.
    Sentiment is not inferred from stars.
    """
    total = len(reviews)

    with_text = int(reviews["has_text"].fillna(False).sum())
    without_text = total - with_text
    with_absa = int(reviews["has_absa"].fillna(False).sum())

    average_stars = (
        float(reviews["stars"].mean())
        if total > 0 else None
    )

    return {
        "total_reviews": total,
        "reviews_with_text": with_text,
        "reviews_without_text": without_text,
        "reviews_with_absa": with_absa,
        "average_stars": (
            round(average_stars, 3)
            if average_stars is not None else None
        ),
    }


def get_business_summary(datasets, business=None):
    """
    Return business-level summary rows.
    """
    df = datasets["business_summary"].copy()

    if business is not None:
        selected = (
            business
            if isinstance(business, (list, tuple, set))
            else [business]
        )
        df = df[df["business_title"].isin(selected)]

    return df.reset_index(drop=True)


def get_absa_summary(datasets):
    """
    Return aspect-level ABSA summary.
    The ABSA dataset represents the main business analysis,
    not competitor ABSA.
    """
    return datasets["aspect_summary"].copy()


def get_sentiment_summary(datasets, year=None, year_month=None):
    """
    Return yearly or monthly ABSA sentiment aggregates.
    """
    if year_month is not None:
        df = datasets["monthly_sentiment"].copy()
        selected = (
            year_month
            if isinstance(year_month, (list, tuple, set))
            else [year_month]
        )
        return df[df["year_month"].isin(selected)].reset_index(drop=True)

    df = datasets["yearly_sentiment"].copy()

    if year is not None:
        selected = (
            year
            if isinstance(year, (list, tuple, set))
            else [year]
        )
        df = df[df["review_year"].isin(
            [int(value) for value in selected]
        )]

    return df.reset_index(drop=True)




# ============================================================
# STAGE_12_10_3A_SENTIMENT_ASPECT_DRILLDOWN
# ============================================================

ABSA_ASPECTS = ["rasa", "harga", "pelayanan", "tempat"]
ABSA_MAIN_BUSINESS = "Bakso Lintang"


def _get_absa_period_source(datasets, business_title=ABSA_MAIN_BUSINESS):
    """
    Prepare ABSA-eligible historical reviews.
    Competitor ABSA is intentionally not generated.
    """
    columns = [
        "reviewId", "business_title", "review_date", "has_absa"
    ]

    if business_title != ABSA_MAIN_BUSINESS:
        return pd.DataFrame()

    df = datasets["historical_reviews"].copy()

    required = columns + [
        f"absa_mentioned_{a}" for a in ABSA_ASPECTS
    ] + [
        f"absa_sentiment_{a}" for a in ABSA_ASPECTS
    ] + [
        f"absa_teacher_confidence_{a}" for a in ABSA_ASPECTS
    ]

    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"Missing ABSA columns: {missing}")

    df = df[df["business_title"] == business_title].copy()
    df = df[df["has_absa"].eq(True)].copy()

    df["_datetime"] = pd.to_datetime(
        df["review_date"],
        format="mixed",
        errors="coerce",
        utc=True
    )

    df = df[df["_datetime"].notna()].copy()

    df["drilldown_year"] = df["_datetime"].dt.year.astype(int)
    df["drilldown_year_month"] = df["_datetime"].dt.strftime("%Y-%m")
    df["drilldown_date"] = df["_datetime"].dt.strftime("%Y-%m-%d")

    return df


def _aggregate_absa_period(
    datasets,
    period,
    business_title=ABSA_MAIN_BUSINESS,
    year=None,
    year_month=None
):
    """
    Aggregate sentiment and aspect metrics for a selected time level.
    One row represents one period x one aspect.
    """
    valid_periods = {
        "year": "drilldown_year",
        "month": "drilldown_year_month",
        "day": "drilldown_date"
    }

    if period not in valid_periods:
        raise ValueError("period must be year, month, or day")

    df = _get_absa_period_source(datasets, business_title)

    output_columns = [
        "period", "period_level", "aspect",
        "total_absa_reviews",
        "mentioned_reviews", "not_mentioned_reviews",
        "positive_reviews", "negative_reviews",
        "unclassified_reviews",
        "average_teacher_confidence"
    ]

    if df.empty:
        return pd.DataFrame(columns=output_columns)

    if year is not None:
        df = df[df["drilldown_year"] == int(year)]

    if year_month is not None:
        df = df[df["drilldown_year_month"] == str(year_month)]

    period_col = valid_periods[period]
    rows = []

    for period_value, period_df in df.groupby(period_col, sort=True):
        total_absa = int(period_df["reviewId"].nunique())

        for aspect in ABSA_ASPECTS:
            mentioned_col = f"absa_mentioned_{aspect}"
            sentiment_col = f"absa_sentiment_{aspect}"
            confidence_col = f"absa_teacher_confidence_{aspect}"

            mentioned_mask = period_df[mentioned_col].eq(True)
            not_mentioned_mask = period_df[mentioned_col].eq(False)

            sentiment = (
                period_df[sentiment_col]
                .astype("string")
                .str.upper()
            )

            positive = int(
                (mentioned_mask & sentiment.eq("POSITIVE")).sum()
            )
            negative = int(
                (mentioned_mask & sentiment.eq("NEGATIVE")).sum()
            )
            mentioned = int(mentioned_mask.sum())

            confidence = pd.to_numeric(
                period_df.loc[mentioned_mask, confidence_col],
                errors="coerce"
            )

            rows.append({
                "period": str(period_value),
                "period_level": period,
                "aspect": aspect,
                "total_absa_reviews": total_absa,
                "mentioned_reviews": mentioned,
                "not_mentioned_reviews": int(not_mentioned_mask.sum()),
                "positive_reviews": positive,
                "negative_reviews": negative,
                "unclassified_reviews": mentioned - positive - negative,
                "average_teacher_confidence": (
                    float(confidence.mean())
                    if confidence.notna().any()
                    else None
                )
            })

    result = pd.DataFrame(rows, columns=output_columns)

    if not result.empty:
        result = result.sort_values(
            ["period", "aspect"]
        ).reset_index(drop=True)

    return result


# ------------------------------------------------------------
# SENTIMENT DATA FOR CHARTS
# ------------------------------------------------------------

def get_sentiment_by_year(datasets, business_title=ABSA_MAIN_BUSINESS):
    """Yearly positive, negative, and unclassified sentiment per aspect."""
    return _aggregate_absa_period(
        datasets, "year", business_title=business_title
    )


def get_sentiment_by_month(
    datasets, year=None, business_title=ABSA_MAIN_BUSINESS
):
    """Monthly sentiment, optionally restricted to a selected year."""
    return _aggregate_absa_period(
        datasets, "month",
        business_title=business_title,
        year=year
    )


def get_sentiment_by_day(
    datasets, year_month=None, business_title=ABSA_MAIN_BUSINESS
):
    """Daily sentiment, optionally restricted to a selected month."""
    return _aggregate_absa_period(
        datasets, "day",
        business_title=business_title,
        year_month=year_month
    )


# ------------------------------------------------------------
# ASPECT ANALYSIS DATA FOR CHARTS
# ------------------------------------------------------------

def get_aspect_analysis_by_year(
    datasets, business_title=ABSA_MAIN_BUSINESS
):
    """Yearly aspect mentions and sentiment distribution."""
    return _aggregate_absa_period(
        datasets, "year", business_title=business_title
    )


def get_aspect_analysis_by_month(
    datasets, year=None, business_title=ABSA_MAIN_BUSINESS
):
    """Monthly aspect analysis, optionally restricted to a year."""
    return _aggregate_absa_period(
        datasets, "month",
        business_title=business_title,
        year=year
    )


def get_aspect_analysis_by_day(
    datasets, year_month=None, business_title=ABSA_MAIN_BUSINESS
):
    """Daily aspect analysis, optionally restricted to a month."""
    return _aggregate_absa_period(
        datasets, "day",
        business_title=business_title,
        year_month=year_month
    )


# ------------------------------------------------------------
# PERIOD OPTIONS FOR DRILL-DOWN CONTROLS
# ------------------------------------------------------------

def get_drilldown_years(
    datasets, business_title=ABSA_MAIN_BUSINESS
):
    df = _get_absa_period_source(datasets, business_title)
    if df.empty:
        return []
    return sorted(df["drilldown_year"].unique().tolist())


def get_drilldown_months(
    datasets, year, business_title=ABSA_MAIN_BUSINESS
):
    df = _get_absa_period_source(datasets, business_title)
    if df.empty:
        return []
    df = df[df["drilldown_year"] == int(year)]
    return sorted(df["drilldown_year_month"].unique().tolist())


def get_drilldown_days(
    datasets, year_month, business_title=ABSA_MAIN_BUSINESS
):
    df = _get_absa_period_source(datasets, business_title)
    if df.empty:
        return []
    df = df[df["drilldown_year_month"] == str(year_month)]
    return sorted(df["drilldown_date"].unique().tolist())


# ------------------------------------------------------------
# REVIEW DETAILS FOR SELECTED PERIOD
# ------------------------------------------------------------

def get_drilldown_reviews(
    datasets,
    year=None,
    year_month=None,
    review_date=None,
    business_title=ABSA_MAIN_BUSINESS
):
    """Return ABSA-eligible review details for the selected period."""
    df = _get_absa_period_source(datasets, business_title)

    if df.empty:
        return df

    if year is not None:
        df = df[df["drilldown_year"] == int(year)]

    if year_month is not None:
        df = df[df["drilldown_year_month"] == str(year_month)]

    if review_date is not None:
        df = df[df["drilldown_date"] == str(review_date)]

    return df.sort_values("review_date").reset_index(drop=True)


def get_drilldown_sentiment_summary(
    datasets,
    business_title=ABSA_MAIN_BUSINESS,
    year=None,
    year_month=None,
    review_date=None
):
    """Aspect-level sentiment summary for a selected period."""
    if review_date is not None:
        df = get_drilldown_reviews(
            datasets,
            year_month=str(review_date)[:7],
            review_date=review_date,
            business_title=business_title
        )
        period = "day"
    elif year_month is not None:
        df = get_drilldown_reviews(
            datasets,
            year_month=year_month,
            business_title=business_title
        )
        period = "month"
    else:
        df = get_drilldown_reviews(
            datasets,
            year=year,
            business_title=business_title
        )
        period = "year"

    if df.empty:
        return pd.DataFrame()

    temp_datasets = {
        "historical_reviews": df.drop(
            columns=[
                "_datetime", "drilldown_year",
                "drilldown_year_month", "drilldown_date"
            ],
            errors="ignore"
        )
    }

    result = _aggregate_absa_period(
        temp_datasets,
        period,
        business_title=business_title,
        year=year if period == "year" else None,
        year_month=year_month if period == "month" else (
            str(review_date)[:7] if period == "day" else None
        )
    )

    if period == "day" and not result.empty:
        result = result[result["period"] == str(review_date)]

    return result.reset_index(drop=True)

