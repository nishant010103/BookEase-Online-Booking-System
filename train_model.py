
import pandas as pd
import numpy as np
import joblib

from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report

np.random.seed(42)

# Generate sample booking dataset
n = 1000

data = pd.DataFrame({
    "category": np.random.randint(0, 5, n),
    "month": np.random.randint(1, 13, n),
    "weekend": np.random.randint(0, 2, n),
    "advance_days": np.random.randint(0, 31, n),
    "people": np.random.randint(1, 8, n)
})

# Generate demand labels for demonstration
score = (
    data["weekend"] * 2 +
    (data["month"].isin([5, 6, 11, 12])).astype(int) * 2 +
    (data["people"] >= 4).astype(int) +
    (data["advance_days"] <= 3).astype(int)
)

data["demand"] = np.where(
    score >= 4, "High",
    np.where(score >= 2, "Medium", "Low")
)

X = data[
    ["category", "month", "weekend", "advance_days", "people"]
]

y = data["demand"]

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42, stratify=y
)

model = RandomForestClassifier(
    n_estimators=100,
    random_state=42
)

model.fit(X_train, y_train)

predictions = model.predict(X_test)

print("Model Accuracy:", accuracy_score(y_test, predictions))
print(classification_report(y_test, predictions))

joblib.dump(model, "model.pkl")

print("Model trained successfully!")
print("model.pkl saved successfully!")


