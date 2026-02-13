"""
MCP Server: Motorcycle Telemetry MLOps
Tools for the full pipeline (generate, train, evaluate) + prediction & monitoring.
"""

import os
import json
import uuid
from datetime import datetime

import numpy as np
import pandas as pd
import psycopg2
from psycopg2.extras import execute_values
from fastmcp import FastMCP
from sklearn.model_selection import train_test_split, GridSearchCV
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler, OneHotEncoder
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_squared_error, r2_score

import mlflow
import mlflow.sklearn
from mlflow.models import infer_signature

mcp = FastMCP("MotoTelemetry")

# ── Configuration ──
MLFLOW_TRACKING_URI = os.getenv(
    "MLFLOW_TRACKING_URI",
    "https://mlflow-ml-telemetry-g5aqd8fwdfgremdc.francecentral-01.azurewebsites.net/",
)
AZURE_STORAGE_CONNECTION_STRING = os.getenv("AZURE_STORAGE_CONNECTION_STRING")
MCP_DATABASE = os.getenv("MCP_DATABASE")  # Neon PostgreSQL connection string
MODEL_NAME = os.getenv("MODEL_NAME", "moto_laptime_lr")
MODEL_VERSION = os.getenv("MODEL_VERSION", None)


def _get_db():
    """Return a new psycopg2 connection to Neon PostgreSQL."""
    return psycopg2.connect(MCP_DATABASE, sslmode="require")

# ── Global model cache (for prediction tools) ──
MODEL = None
MODEL_METADATA = {}


def _load_model():
    """Load the latest model from MLflow registry for prediction tools."""
    global MODEL, MODEL_METADATA
    try:
        mlflow.set_tracking_uri(MLFLOW_TRACKING_URI)
        model_uri = (
            f"models:/{MODEL_NAME}/{MODEL_VERSION}"
            if MODEL_VERSION
            else f"models:/{MODEL_NAME}/latest"
        )
        MODEL = mlflow.pyfunc.load_model(model_uri)
        MODEL_METADATA = {
            "model_name": MODEL_NAME,
            "run_id": MODEL.metadata.run_id,
            "model_uri": model_uri,
        }
        print(f"Model loaded: {MODEL_NAME} (run: {MODEL_METADATA['run_id'][:8]})")
    except Exception as e:
        print(f"Warning: Could not load model at startup: {e}")
        print("Prediction tools won't work until a model is trained and registered.")


# ═══════════════════════════════════════════════════════════
#  Pipeline Tools (called by the Airflow DAG)
# ═══════════════════════════════════════════════════════════


@mcp.tool()
def generate_data(n_samples: int = 600, seed: int = 42) -> str:
    """Generate synthetic motorcycle telemetry data and store it in PostgreSQL.

    Args:
        n_samples: Number of samples to generate (default: 600)
        seed: Random seed for reproducibility (default: 42)
    """
    np.random.seed(seed)
    batch_id = str(uuid.uuid4())

    df = pd.DataFrame(
        {
            "avg_speed": np.random.normal(110, 15, n_samples),
            "max_speed": np.random.normal(240, 20, n_samples),
            "avg_throttle": np.random.uniform(40, 90, n_samples),
            "brake_events": np.random.randint(10, 45, n_samples),
            "lean_angle_avg": np.random.normal(38, 5, n_samples),
            "lean_angle_max": np.random.normal(52, 6, n_samples),
            "gear_changes": np.random.randint(20, 55, n_samples),
            "track_temperature": np.random.uniform(15, 40, n_samples),
            "rider_level": np.random.choice(
                ["beginner", "intermediate", "advanced"], n_samples
            ),
        }
    )

    df["lap_time_seconds"] = (
        210
        - df["avg_speed"] * 0.45
        - df["avg_throttle"] * 0.10
        + df["brake_events"] * 0.35
        + np.random.normal(0, 6, n_samples)
    )

    # Introduce 3% missing values for realistic scenarios
    for col in ["avg_speed", "avg_throttle", "rider_level"]:
        idx = np.random.choice(df.index, size=int(0.03 * n_samples), replace=False)
        df.loc[idx, col] = np.nan

    # ── Insert into PostgreSQL ──
    columns = [
        "avg_speed", "max_speed", "avg_throttle", "brake_events",
        "lean_angle_avg", "lean_angle_max", "gear_changes",
        "track_temperature", "rider_level", "lap_time_seconds",
    ]
    rows = []
    for _, row in df.iterrows():
        rows.append((
            batch_id,
            None if pd.isna(row["avg_speed"]) else float(row["avg_speed"]),
            float(row["max_speed"]),
            None if pd.isna(row["avg_throttle"]) else float(row["avg_throttle"]),
            int(row["brake_events"]),
            float(row["lean_angle_avg"]),
            float(row["lean_angle_max"]),
            int(row["gear_changes"]),
            float(row["track_temperature"]),
            None if pd.isna(row["rider_level"]) else row["rider_level"],
            float(row["lap_time_seconds"]),
        ))

    conn = _get_db()
    try:
        with conn.cursor() as cur:
            execute_values(
                cur,
                """INSERT INTO telemetry
                   (batch_id, avg_speed, max_speed, avg_throttle, brake_events,
                    lean_angle_avg, lean_angle_max, gear_changes,
                    track_temperature, rider_level, lap_time_seconds)
                   VALUES %s""",
                rows,
            )
        conn.commit()
    finally:
        conn.close()

    return json.dumps(
        {
            "status": "success",
            "batch_id": batch_id,
            "n_samples": n_samples,
            "message": f"Generated {n_samples} samples -> PostgreSQL (batch {batch_id[:8]})",
        }
    )


@mcp.tool()
def train_model(experiment_name: str, batch_id: str | None = None) -> str:
    """Train a Linear Regression model on motorcycle telemetry data with GridSearchCV.

    Reads data from PostgreSQL. Uses the given batch or the latest one.
    Logs parameters, metrics and model artifact to the specified MLflow experiment.

    Args:
        experiment_name: Name of the MLflow experiment to log the run into.
                         The experiment must already exist (use create_experiment first).
        batch_id: UUID of the data batch to use. If omitted, uses the most recent batch.
    """
    conn = _get_db()
    try:
        if batch_id:
            df = pd.read_sql(
                "SELECT * FROM telemetry WHERE batch_id = %s",
                conn,
                params=(batch_id,),
            )
        else:
            # Get latest batch
            df = pd.read_sql(
                """SELECT * FROM telemetry
                   WHERE batch_id = (
                       SELECT batch_id FROM telemetry
                       ORDER BY created_at DESC LIMIT 1
                   )""",
                conn,
            )
    finally:
        conn.close()

    if df.empty:
        return json.dumps({"status": "error", "message": "No telemetry data found in database. Run generate_data first."})

    # Drop DB-specific columns before training
    df = df.drop(columns=["id", "batch_id", "created_at"])

    y = df["lap_time_seconds"]
    X = df.drop(columns=["lap_time_seconds"])
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42
    )

    num_features = [
        "avg_speed",
        "max_speed",
        "avg_throttle",
        "brake_events",
        "lean_angle_avg",
        "lean_angle_max",
        "gear_changes",
        "track_temperature",
    ]
    cat_features = ["rider_level"]

    preprocessor = ColumnTransformer(
        transformers=[
            (
                "num",
                Pipeline(
                    [
                        ("imputer", SimpleImputer(strategy="mean")),
                        ("scaler", StandardScaler()),
                    ]
                ),
                num_features,
            ),
            (
                "cat",
                Pipeline(
                    [
                        ("imputer", SimpleImputer(strategy="most_frequent")),
                        ("encoder", OneHotEncoder(handle_unknown="ignore")),
                    ]
                ),
                cat_features,
            ),
        ]
    )

    model = Pipeline(
        [
            ("preprocessor", preprocessor),
            ("model", LinearRegression()),
        ]
    )

    grid = GridSearchCV(
        estimator=model,
        param_grid={
            "model__fit_intercept": [True, False],
            "model__positive": [True, False],
        },
        cv=5,
        scoring="neg_mean_squared_error",
        n_jobs=-1,
    )

    mlflow.set_tracking_uri(MLFLOW_TRACKING_URI)
    experiment = mlflow.get_experiment_by_name(experiment_name)
    if experiment is None:
        return json.dumps({
            "status": "error",
            "message": f"Experiment '{experiment_name}' not found. Use create_experiment first.",
        })

    with mlflow.start_run(
        experiment_id=experiment.experiment_id,
        run_name=f"mcp_{datetime.now().strftime('%d-%m-%Y_%H-%M-%S')}",
    ):
        grid.fit(X_train, y_train)
        best_model = grid.best_estimator_

        y_pred = best_model.predict(X_test)
        mse = float(mean_squared_error(y_test, y_pred))
        rmse = float(np.sqrt(mse))
        r2 = float(r2_score(y_test, y_pred))

        mlflow.log_params(grid.best_params_)
        mlflow.log_metric("mse", mse)
        mlflow.log_metric("rmse", rmse)
        mlflow.log_metric("r2", r2)

        signature = infer_signature(X_train, best_model.predict(X_train))
        model_info = mlflow.sklearn.log_model(
            best_model,
            artifact_path="LinearRegression",
            signature=signature,
        )

        run_id = mlflow.active_run().info.run_id

    return json.dumps(
        {
            "status": "success",
            "run_id": run_id,
            "r2": r2,
            "mse": mse,
            "rmse": rmse,
            "model_uri": model_info.model_uri,
            "best_params": grid.best_params_,
            "message": f"Training done: MSE={mse:.3f} | RMSE={rmse:.3f} | R2={r2:.3f}",
        }
    )


@mcp.tool()
def evaluate_model(run_id: str, r2: float, threshold: float = 0.5) -> str:
    """Evaluate model quality and register it in MLflow Registry if it passes.

    Args:
        run_id: MLflow run ID of the trained model
        r2: R2 score of the model
        threshold: Minimum R2 score to pass (default: 0.5)
    """
    passed = r2 >= threshold

    result = {
        "status": "passed" if passed else "failed",
        "r2": r2,
        "threshold": threshold,
        "run_id": run_id,
    }

    if not passed:
        result["message"] = (
            f"Model FAILED: R2={r2:.3f} below threshold ({threshold}). "
            f"Run ID: {run_id}"
        )
        return json.dumps(result)

    # Quality gate passed -> register the model
    mlflow.set_tracking_uri(MLFLOW_TRACKING_URI)
    model_uri = f"runs:/{run_id}/LinearRegression"
    reg = mlflow.register_model(model_uri=model_uri, name=MODEL_NAME)

    result["registered"] = True
    result["model_version"] = reg.version
    result["message"] = (
        f"Model passed: R2={r2:.3f} (threshold={threshold}). "
        f"Registered {reg.name} v{reg.version}"
    )

    # Reload model for prediction tools
    _load_model()

    return json.dumps(result)


# ═══════════════════════════════════════════════════════════
#  Data Tools
# ═══════════════════════════════════════════════════════════


@mcp.tool()
def list_batches(limit: int = 10) -> str:
    """List recent telemetry data batches stored in PostgreSQL.

    Args:
        limit: Maximum number of batches to return (default: 10)
    """
    conn = _get_db()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """SELECT batch_id,
                          COUNT(*) AS n_samples,
                          MIN(created_at) AS created_at
                   FROM telemetry
                   GROUP BY batch_id
                   ORDER BY MIN(created_at) DESC
                   LIMIT %s""",
                (limit,),
            )
            rows = cur.fetchall()
    finally:
        conn.close()

    if not rows:
        return "No batches found in database."

    lines = ["Telemetry batches:"]
    for batch_id, n_samples, created_at in rows:
        lines.append(f"  - {batch_id}  ({n_samples} samples, {created_at:%Y-%m-%d %H:%M})")
    return "\n".join(lines)


# ═══════════════════════════════════════════════════════════
#  Prediction & Monitoring Tools
# ═══════════════════════════════════════════════════════════


@mcp.tool()
def predict_lap_time(
    avg_speed: float,
    max_speed: float,
    avg_throttle: float,
    brake_events: int,
    lean_angle_avg: float,
    lean_angle_max: float,
    gear_changes: int,
    track_temperature: float,
    rider_level: str,
) -> str:
    """Predict motorcycle lap time from telemetry data.

    Args:
        avg_speed: Average speed in km/h (typically 80-140)
        max_speed: Maximum speed in km/h (typically 200-280)
        avg_throttle: Average throttle position in % (40-90)
        brake_events: Number of brake events per lap (10-45)
        lean_angle_avg: Average lean angle in degrees (28-48)
        lean_angle_max: Maximum lean angle in degrees (40-64)
        gear_changes: Number of gear changes per lap (20-55)
        track_temperature: Track temperature in Celsius (15-40)
        rider_level: Rider experience level (beginner, intermediate, advanced)
    """
    if MODEL is None:
        return "Error: No model loaded. Run the pipeline first (generate_data -> train_model -> evaluate_model)."

    input_df = pd.DataFrame(
        [
            {
                "avg_speed": avg_speed,
                "max_speed": max_speed,
                "avg_throttle": avg_throttle,
                "brake_events": brake_events,
                "lean_angle_avg": lean_angle_avg,
                "lean_angle_max": lean_angle_max,
                "gear_changes": gear_changes,
                "track_temperature": track_temperature,
                "rider_level": rider_level,
            }
        ]
    )

    prediction = MODEL.predict(input_df)
    lap_time = float(prediction[0])
    minutes = int(lap_time) // 60
    seconds = lap_time % 60

    return (
        f"Predicted lap time: {lap_time:.2f} seconds ({minutes}m {seconds:.2f}s)\n"
        f"Model: {MODEL_METADATA['model_name']} (run: {MODEL_METADATA['run_id'][:8]})"
    )


@mcp.tool()
def get_model_info() -> str:
    """Get information about the currently loaded prediction model."""
    if MODEL is None:
        return "No model loaded."

    mlflow.set_tracking_uri(MLFLOW_TRACKING_URI)
    client = mlflow.MlflowClient()
    run = client.get_run(MODEL_METADATA["run_id"])
    metrics = run.data.metrics
    params = run.data.params

    info_lines = [
        f"Model: {MODEL_METADATA['model_name']}",
        f"Run ID: {MODEL_METADATA['run_id']}",
        f"Model URI: {MODEL_METADATA['model_uri']}",
        "",
        "Parameters:",
    ]
    for k, v in params.items():
        info_lines.append(f"  {k}: {v}")
    info_lines.append("")
    info_lines.append("Metrics:")
    for k, v in metrics.items():
        info_lines.append(f"  {k}: {v:.4f}" if isinstance(v, float) else f"  {k}: {v}")

    return "\n".join(info_lines)


@mcp.tool()
def create_experiment(name: str) -> str:
    """Create a new MLflow experiment on the tracking server.

    Args:
        name: Name of the experiment to create. Must be unique.
    """
    mlflow.set_tracking_uri(MLFLOW_TRACKING_URI)

    # Check if experiment already exists
    existing = mlflow.get_experiment_by_name(name)
    if existing:
        return json.dumps({
            "status": "exists",
            "experiment_id": existing.experiment_id,
            "name": existing.name,
            "message": f"Experiment '{name}' already exists (ID: {existing.experiment_id}).",
        })

    experiment_id = mlflow.create_experiment(name)
    return json.dumps({
        "status": "created",
        "experiment_id": experiment_id,
        "name": name,
        "message": f"Experiment '{name}' created (ID: {experiment_id}).",
    })


@mcp.tool()
def list_experiments() -> str:
    """List all MLflow experiments on the tracking server."""
    mlflow.set_tracking_uri(MLFLOW_TRACKING_URI)
    experiments = mlflow.search_experiments()
    lines = [f"- {e.name} (ID: {e.experiment_id})" for e in experiments]
    return "MLflow Experiments:\n" + "\n".join(lines)


if __name__ == "__main__":
    _load_model()
    mcp.run("streamable-http", host="0.0.0.0", port=int(os.environ.get("PORT", 8000)))
