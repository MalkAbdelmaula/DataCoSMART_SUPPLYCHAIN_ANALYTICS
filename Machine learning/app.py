
import streamlit as st
import pandas as pd
import numpy as np
import joblib
import matplotlib.pyplot as plt

from datetime import date, time
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error


# =====================================================
# 1. PAGE CONFIGURATION
# =====================================================

st.set_page_config(
    page_title="Supply Chain Analytics",
    page_icon="📊",
    layout="wide"
)

st.title("Supply Chain Financial Analytics")

st.caption(
    "Machine Learning | Financial Risk | Demand Forecasting"
)


# =====================================================
# 2. LOAD DATA
# =====================================================

@st.cache_data
def load_data():

    data = pd.read_csv(
        "ML_coData_supplychain_dataset.csv",
        low_memory=False
    )

    data["order_datetime"] = pd.to_datetime(
        data["order_datetime"],
        errors="coerce"
    )

    data = data.dropna(
        subset=["order_datetime", "order_id"]
    )

    orders = data.groupby("order_id").agg({

        "order_datetime": "first",
        "quantity": "sum",
        "product_price": "mean",
        "discount_rate": "mean",
        "profit_per_order": "sum",
        "market": "first",
        "order_region": "first",
        "order_country": "first",
        "payment_type": "first",
        "shipping_mode": "first"

    }).reset_index()

    orders["Financial_Loss"] = (
        orders["profit_per_order"] < 0
    ).astype(int)

    orders["Loss_Amount"] = np.where(
        orders["profit_per_order"] < 0,
        -orders["profit_per_order"],
        0
    )

    return orders


# =====================================================
# 3. LOAD MODELS
# =====================================================

@st.cache_resource
def load_models():

    prediction_model = joblib.load(
        "financial_loss_model.pkl"
    )

    loss_forecast_model = joblib.load(
        "financial_loss_forecast.pkl"
    )

    late_delivery_model = joblib.load(
        "late_delivery_model.pkl"
    )

    return (
        prediction_model,
        loss_forecast_model,
        late_delivery_model
    )


@st.cache_data
def load_options():

    return pd.read_csv("options.csv")


orders = load_data()

model, forecast_model, late_model = load_models()

late_options = load_options()


# =====================================================
# 4. WEEKLY ORDER FORECAST FUNCTION
# =====================================================

def forecast_market(weekly):

    zero_weeks = weekly[weekly == 0]

    if len(zero_weeks) > 0:

        weekly = weekly[
            weekly.index > zero_weeks.index[-1]
        ]

    weekly = weekly.iloc[1:-1]

    if len(weekly) < 8:
        return None

    ma_mae = None
    lr_mae = None

    if len(weekly) >= 16:

        train = weekly.iloc[:-8]
        test = weekly.iloc[-8:]

        ma_prediction = np.full(
            len(test),
            train.tail(8).mean()
        )

        ma_mae = mean_absolute_error(
            test.values,
            ma_prediction
        )

        x_train = np.arange(
            len(train)
        ).reshape(-1, 1)

        x_test = np.arange(
            len(train),
            len(weekly)
        ).reshape(-1, 1)

        lr_model = LinearRegression()

        lr_model.fit(
            x_train,
            train.values
        )

        lr_prediction = lr_model.predict(x_test)

        lr_mae = mean_absolute_error(
            test.values,
            lr_prediction
        )

        best_model = (
            "Linear Regression"
            if lr_mae < ma_mae
            else "Moving Average"
        )

    else:

        best_model = "Moving Average"

    x_future = np.arange(
        len(weekly),
        len(weekly) + 8
    ).reshape(-1, 1)

    if best_model == "Linear Regression":

        x_all = np.arange(
            len(weekly)
        ).reshape(-1, 1)

        lr_model = LinearRegression()

        lr_model.fit(
            x_all,
            weekly.values
        )

        forecast = lr_model.predict(x_future)

    else:

        average_orders = weekly.tail(8).mean()

        forecast = np.full(
            8,
            average_orders
        )

    forecast = np.maximum(0, forecast)

    future = pd.date_range(
        start=weekly.index[-1] + pd.Timedelta(days=7),
        periods=8,
        freq="W-SUN"
    )

    return {

        "weekly": weekly,
        "forecast": forecast,
        "future": future,

        "best_model": best_model,

        "ma_mae": ma_mae,
        "lr_mae": lr_mae,

        "data_until": weekly.index[-1].date(),

        "weekly_orders": round(forecast.mean()),

        "daily_orders": round(
            forecast.mean() / 7
        )
    }


# =====================================================
# 5. SIDEBAR NAVIGATION
# =====================================================

st.sidebar.title("📊 Supply Chain Analytics")

page = st.sidebar.radio(

    "Navigation",

    [
        "Executive Overview",
        "Market Analysis",
        "Monthly Loss Forecasting",
        "Weekly Order Forecast",
        "Order Prediction",
        "Late Delivery Prediction"
    ]

)


# =====================================================
# 6. EXECUTIVE OVERVIEW
# =====================================================

if page == "Executive Overview":

    st.header("Executive Overview")

    total_orders = len(orders)

    loss_orders = orders["Financial_Loss"].sum()

    total_loss = orders["Loss_Amount"].sum()

    loss_rate = (
        loss_orders / total_orders * 100
        if total_orders > 0 else 0
    )

    total_profit = orders["profit_per_order"].sum()

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Total Orders",
        f"{total_orders:,}"
    )

    col2.metric(
        "Loss Orders",
        f"{loss_orders:,}"
    )

    col3.metric(
        "Loss Rate",
        f"{loss_rate:.2f}%"
    )

    col4.metric(
        "Total Financial Loss",
        f"${total_loss:,.2f}"
    )

    st.metric(
        "Net Profit",
        f"${total_profit:,.2f}"
    )

    st.divider()

    # Loss by Market

    st.subheader("Financial Loss by Market")

    market_loss = (
        orders.groupby("market")["Loss_Amount"]
        .sum()
        .sort_values(ascending=False)
    )

    st.bar_chart(market_loss)

    # Monthly Loss

    st.subheader("Monthly Financial Loss")

    monthly_data = orders.copy()

    monthly_data["Month"] = (
        monthly_data["order_datetime"]
        .dt.to_period("M")
        .dt.to_timestamp()
    )

    monthly_summary = (
        monthly_data.groupby("Month")["Loss_Amount"]
        .sum()
        .sort_index()
    )

    st.line_chart(monthly_summary)


# =====================================================
# 7. MARKET ANALYSIS
# =====================================================

elif page == "Market Analysis":

    st.header("Market Analysis")

    market_summary = orders.groupby("market").agg(

        Total_Orders=("order_id", "count"),

        Loss_Orders=("Financial_Loss", "sum"),

        Total_Loss=("Loss_Amount", "sum"),

        Total_Profit=("profit_per_order", "sum")

    ).reset_index()

    market_summary["Loss_Rate"] = (

        market_summary["Loss_Orders"] /

        market_summary["Total_Orders"] * 100

    )

    market_summary = market_summary.sort_values(
        "Total_Loss",
        ascending=False
    )

    st.subheader("Market Performance")

    st.dataframe(

        market_summary.style.format({

            "Total_Loss": "${:,.2f}",

            "Total_Profit": "${:,.2f}",

            "Loss_Rate": "{:.2f}%"

        }),

        use_container_width=True,

        hide_index=True

    )

    st.subheader("Financial Loss by Market")

    st.bar_chart(
        market_summary.set_index("market")["Total_Loss"]
    )

    st.subheader("Select Market")

    selected_market = st.selectbox(
        "Market",
        market_summary["market"].tolist()
    )

    selected = market_summary[
        market_summary["market"] == selected_market
    ].iloc[0]

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Total Orders",
        f"{selected['Total_Orders']:,}"
    )

    col2.metric(
        "Loss Orders",
        f"{selected['Loss_Orders']:,}"
    )

    col3.metric(
        "Loss Rate",
        f"{selected['Loss_Rate']:.2f}%"
    )


# =====================================================
# 8. MONTHLY LOSS FORECASTING
# =====================================================

elif page == "Monthly Loss Forecasting":

    st.header("Monthly Financial Loss Forecasting")

    st.write(
        "Forecast future supply chain financial losses "
        "using our SARIMAX time-series model."
    )

    monthly_data = orders.copy()

    monthly_data["Month"] = (

        monthly_data["order_datetime"]

        .dt.to_period("M")

        .dt.to_timestamp()

    )

    historical = (
        monthly_data.groupby("Month")["Loss_Amount"]
        .sum()
        .sort_index()
    )

    historical = historical.asfreq(
        "MS",
        fill_value=0
    )

    st.subheader("Historical Financial Loss")

    st.line_chart(historical)

    st.divider()

    months = st.slider(

        "Number of Months to Forecast",

        min_value=1,

        max_value=6,

        value=6

    )

    forecast_result = forecast_model.get_forecast(
        steps=months
    )

    forecast_values = (
        forecast_result.predicted_mean.clip(lower=0)
    )

    forecast_df = pd.DataFrame({

        "Month": forecast_values.index,

        "Forecasted_Loss": forecast_values.values

    })

    forecast_df["Month"] = (
        forecast_df["Month"].dt.strftime("%Y-%m")
    )

    st.subheader("Forecast Results")

    st.dataframe(

        forecast_df.style.format({

            "Forecasted_Loss": "${:,.2f}"

        }),

        use_container_width=True,

        hide_index=True

    )

    total_forecast = forecast_df[
        "Forecasted_Loss"
    ].sum()

    st.metric(

        "Expected Total Financial Loss",

        f"${total_forecast:,.2f}"

    )

    st.subheader("Future Financial Loss Forecast")

    st.bar_chart(

        forecast_df.set_index("Month")[
            "Forecasted_Loss"
        ]

    )


# =====================================================
# 9. WEEKLY ORDER FORECAST
# =====================================================

elif page == "Weekly Order Forecast":

    st.header("Weekly Order Forecast")

    st.write(
        "Forecast the expected number of orders "
        "for each market during the next 8 weeks."
    )

    weekly_data = orders.copy()

    weekly_data["date"] = pd.to_datetime(
        weekly_data["order_datetime"],
        errors="coerce"
    )

    weekly_data = weekly_data.dropna(
        subset=["date", "market", "order_id"]
    )

    st.write(
        "Orders used:",
        f"{len(weekly_data):,}"
    )

    # All Markets Summary

    summary = []

    for name, rows in weekly_data.groupby("market"):

        weekly = rows.set_index("date").resample(
            "W-SUN"
        )["order_id"].nunique()

        result = forecast_market(weekly)

        if result is None:
            continue

        summary.append({

            "Market": name,

            "Data Until": result["data_until"],

            "Weekly Orders": result["weekly_orders"],

            "Daily Orders": result["daily_orders"],

            "Best Model": result["best_model"],

            "Moving Average MAE": (

                round(result["ma_mae"], 2)

                if result["ma_mae"] is not None

                else "N/A"

            ),

            "Linear Regression MAE": (

                round(result["lr_mae"], 2)

                if result["lr_mae"] is not None

                else "N/A"

            )

        })

    st.subheader(
        "All Markets Summary - Next 8 Weeks"
    )

    summary_df = pd.DataFrame(summary)

    if summary_df.empty:

        st.warning(
            "Not enough weekly data for forecasting."
        )

        st.stop()

    st.dataframe(

        summary_df,

        hide_index=True,

        use_container_width=True

    )

    st.divider()

    # Select Market

    market = st.selectbox(

        "Select Market",

        sorted(weekly_data["market"].unique())

    )

    data = weekly_data[
        weekly_data["market"] == market
    ]

    weekly = data.set_index("date").resample(
        "W-SUN"
    )["order_id"].nunique()

    result = forecast_market(weekly)

    if result is None:

        st.warning(
            "Not enough data for this market."
        )

        st.stop()

    weekly = result["weekly"]

    forecast = result["forecast"]

    future = result["future"]

    st.subheader(market)

    st.write(
        "Data Until:",
        result["data_until"]
    )

    col1, col2, col3 = st.columns(3)

    col1.metric(

        "Expected Weekly Orders",

        result["weekly_orders"]

    )

    col2.metric(

        "Expected Daily Orders",

        result["daily_orders"]

    )

    col3.metric(

        "Best Model",

        result["best_model"]

    )

    # Model Performance

    st.subheader("Model Performance")

    if result["ma_mae"] is not None:

        col1, col2 = st.columns(2)

        col1.metric(

            "Moving Average MAE",

            round(result["ma_mae"], 2)

        )

        col2.metric(

            "Linear Regression MAE",

            round(result["lr_mae"], 2)

        )

    # Historical Trends

    st.subheader("Weekly Order Trends")

    fig, ax = plt.subplots(figsize=(16, 6))

    actual_x = np.arange(
        1,
        len(weekly) + 1
    )

    actual_labels = [

        f"{d.isocalendar().year} - "
        f"Week {d.isocalendar().week}"

        for d in weekly.index

    ]

    future_labels = [

        f"{d.isocalendar().year} - "
        f"Week {d.isocalendar().week}"

        for d in future

    ]

    ax.plot(

        actual_x,

        weekly.values,

        color="#168F72",

        linewidth=2.5,

        marker="o",

        markersize=5,

        markerfacecolor="white",

        label="Actual Orders"

    )

    ax.set_title(

        "Weekly Order Trends - " + market,

        fontsize=16,

        fontweight="bold"

    )

    ax.set_xlabel("Year - Week Number")

    ax.set_ylabel("Number of Orders")

    ax.set_xticks(actual_x[::2])

    ax.set_xticklabels(

        actual_labels[::2],

        rotation=45,

        ha="right"

    )

    ax.grid(
        True,
        linestyle="--",
        alpha=0.25
    )

    ax.spines["top"].set_visible(False)

    ax.spines["right"].set_visible(False)

    ax.legend(frameon=False)

    fig.tight_layout()

    st.pyplot(fig)

    plt.close(fig)

    # Future Forecast

    st.subheader("Demand Forecast - Next 8 Weeks")

    fig, ax = plt.subplots(figsize=(16, 6))

    future_x = np.arange(

        len(weekly) + 1,

        len(weekly) + 9

    )

    ax.plot(

        actual_x,

        weekly.values,

        color="#168F72",

        linewidth=2.8,

        marker="o",

        markersize=5,

        label="Actual Orders",

        zorder=3

    )

    forecast_x = np.concatenate(

        ([len(weekly)], future_x)

    )

    forecast_y = np.concatenate(

        ([weekly.values[-1]], forecast)

    )

    ax.plot(

        forecast_x,

        forecast_y,

        color="#8B4968",

        linewidth=2.8,

        linestyle="--",

        marker="o",

        markersize=6,

        label="Forecast",

        zorder=4

    )

    ax.fill_between(

        future_x,

        forecast,

        weekly.values[-1],

        color="#8B4968",

        alpha=0.08

    )

    ax.axvline(

        len(weekly),

        color="gray",

        linestyle=":",

        linewidth=1.5,

        label="Forecast Start"

    )

    all_labels = actual_labels + future_labels

    all_weeks = np.arange(

        1,

        len(weekly) + 9

    )

    ax.set_xticks(all_weeks[::2])

    ax.set_xticklabels(

        all_labels[::2],

        rotation=45,

        ha="right",

        fontsize=9

    )

    ax.set_title(

        "Weekly Order Forecast - " + market,

        fontsize=16,

        fontweight="bold"

    )

    ax.set_xlabel("Year - Week Number")

    ax.set_ylabel("Number of Orders")

    ax.grid(
        True,
        linestyle="--",
        alpha=0.25
    )

    ax.spines["top"].set_visible(False)

    ax.spines["right"].set_visible(False)

    ax.legend(frameon=False)

    fig.tight_layout()

    st.pyplot(fig)

    plt.close(fig)

    # Future Forecast Table

    st.subheader("Next 8 Weeks Forecast")

    weekly_forecast_df = pd.DataFrame({

        "Week": future_labels,

        "Forecasted Orders": np.round(forecast).astype(int)

    })

    st.dataframe(

        weekly_forecast_df,

        hide_index=True,

        use_container_width=True

    )


# =====================================================
# 10. FINANCIAL LOSS PREDICTION
# =====================================================

elif page == "Order Prediction":

    st.header("Financial Loss Prediction")

    st.write(

        "Enter order information to predict "
        "whether the order is likely to generate "
        "a financial loss."

    )

    col1, col2 = st.columns(2)

    with col1:

        quantity = st.number_input(

            "Quantity",

            min_value=1,

            value=2

        )

        product_price = st.number_input(

            "Product Price",

            min_value=0.0,

            value=100.0

        )

        discount_rate = st.number_input(

            "Discount Rate",

            min_value=0.0,

            max_value=1.0,

            value=0.10

        )

        market = st.selectbox(

            "Market",

            sorted(orders["market"].dropna().unique())

        )

    with col2:

        order_region = st.selectbox(

            "Order Region",

            sorted(orders["order_region"].dropna().unique())

        )

        order_country = st.selectbox(

            "Order Country",

            sorted(orders["order_country"].dropna().unique())

        )

        payment_type = st.selectbox(

            "Payment Type",

            sorted(orders["payment_type"].dropna().unique())

        )

        shipping_mode = st.selectbox(

            "Shipping Mode",

            sorted(orders["shipping_mode"].dropna().unique())

        )

    st.divider()

    if st.button(

        "Predict Financial Loss",

        type="primary"

    ):

        input_data = pd.DataFrame([{

            "quantity": quantity,

            "product_price": product_price,

            "discount_rate": discount_rate,

            "market": market,

            "order_region": order_region,

            "order_country": order_country,

            "payment_type": payment_type,

            "shipping_mode": shipping_mode

        }])

        prediction = model.predict(
            input_data
        )[0]

        probability = model.predict_proba(
            input_data
        )[0][1]

        st.subheader("Prediction Result")

        if prediction == 1:

            st.error(
                "Financial Loss Predicted"
            )

        else:

            st.success(
                "No Financial Loss Predicted"
            )

        st.metric(

            "Financial Loss Probability",

            f"{probability:.2%}"

        )

        st.progress(
            float(probability)
        )


# =====================================================
# 11. LATE DELIVERY PREDICTION - GBC
# =====================================================

elif page == "Late Delivery Prediction":

    st.header("Late Delivery Prediction")

    st.write(
        "HistGradientBoostingClassifier (GBC) "
        "predicts the probability of late delivery."
    )

    st.divider()

    col1, col2 = st.columns(2)

    with col1:

        shipping_mode = st.selectbox(

            "Shipping Mode",

            sorted(
                late_options["shipping_mode"]
                .dropna()
                .unique()
            )

        )

        order_country = st.selectbox(

            "Order Country",

            sorted(
                late_options["order_country"]
                .dropna()
                .unique()
            )

        )

        payment_type = st.selectbox(

            "Payment Type",

            sorted(
                late_options["payment_type"]
                .dropna()
                .unique()
            )

        )

        order_date = st.date_input(

            "Order Date",

            value=date(2018, 1, 15)

        )

        order_time = st.time_input(

            "Order Time",

            value=time(14, 30)

        )

    with col2:

        quantity = st.number_input(

            "Total Quantity",

            min_value=1,

            value=2

        )

        sales = st.number_input(

            "Total Sales",

            min_value=0.0,

            value=200.0

        )

        discount_rate = st.slider(

            "Average Discount Rate",

            min_value=0.0,

            max_value=0.25,

            value=0.10

        )

    st.divider()

    if st.button(

        "Predict Late Delivery",

        type="primary"

    ):

        country_data = late_options[
            late_options["order_country"] == order_country
        ]

        if country_data.empty:

            st.error(
                "Country information not found."
            )

        else:

            place = country_data.iloc[0]

            input_data = pd.DataFrame([{

                "shipping_mode": shipping_mode,

                "market": place["market"],

                "order_region": place["order_region"],

                "order_country": order_country,

                "payment_type": payment_type,

                "month": order_date.month,

                "day_of_week": order_date.weekday(),

                "hour": order_time.hour,

                "quantity": quantity,

                "sales": sales,

                "discount_rate": discount_rate

            }])

            probability = late_model.predict_proba(
                input_data
            )[0, 1]

            prediction = int(probability >= 0.5)

            st.subheader("Prediction Result")

            st.metric(

                "Late Delivery Probability",

                f"{probability:.2%}"

            )

            st.progress(float(probability))

            if prediction == 1:

                st.error(
                    "⚠️ This order is likely to experience late delivery."
                )

            else:

                st.success(
                    "✅ This order is likely NOT to be late."
                )


# =====================================================
# 12. FOOTER
# =====================================================

st.divider()

st.caption(
    "Supply Chain Analytics | Financial Loss Prediction | "
    "Late Delivery Prediction | Demand Forecasting"
)
