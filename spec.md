# Predictive MLOps
## An Intelligent Human-in-the-Loop Framework for ML Model Health Monitoring, Degradation Diagnosis and Optimization

# 1. Introduction

### 1.1 Purpose

Predictive MLOps is a multi-user platform designed to monitor existing machine learning models, detect potential model degradation, diagnose possible causes, and recommend corrective actions.

The platform supports both uploaded ML model files and externally deployed models connected through REST APIs.

It incorporates a Human-in-the-Loop approach, allowing users to review recommendations, approve optimization activities, compare candidate models, and control model version promotion.

### 1.2 Problem Statement

Machine learning models deployed in real-world applications may experience performance degradation due to data drift, concept drift, data quality issues, and changing data patterns.

Identifying the causes and improving model performance often requires considerable ML expertise and manual effort.

There is a need for an intelligent platform that automates model health monitoring and degradation diagnosis while assisting users with model improvement and optimization.

### 1.3 Project Objectives

- Monitor existing machine learning models.
- Detect data drift and potential performance degradation.
- Identify possible causes of model degradation.
- Generate corrective recommendations.
- Support classification and regression models.
- Integrate uploaded models and externally deployed models.
- Provide optional model retraining and optimization.
- Support human approval throughout the optimization workflow.
- Maintain model versions and historical monitoring reports.
- Reduce manual model maintenance effort.

# 2. Project Scope

The platform will support:

1. Existing model registration.
2. File-based model integration.
3. REST API-based model integration.
4. Dataset management.
5. Automated model health monitoring.
6. Data drift and quality analysis.
7. Prediction and performance monitoring.
8. Degradation diagnosis.
9. Recommendation generation.
10. Human-in-the-Loop approval.
11. Optional algorithm selection and optimization.
12. Model evaluation and comparison.
13. Model versioning and rollback.
14. Dashboard and reporting.
15. In-app notifications.
16. User activity logs.

The platform will monitor existing models rather than requiring users to develop new ML models.

Retraining and optimization will be optional and dependent on available training data, model artifacts, preprocessing configurations, and compatible execution capabilities.

# 3. User Management

### 3.1 Authentication

- User registration.
- User login.
- JWT-based authentication.
- Protected application routes.
- Secure logout.

### 3.2 User Roles

The initial version will have a single role: User.

Each user can manage their own:
- Models.
- Datasets.
- Monitoring configurations.
- Reports.
- Diagnosis results.
- Optimization jobs.
- Model versions.
- Notifications.

### 3.3 Data Isolation

Strict user-level data isolation is mandatory.

Users must never access another user's models, datasets, files, reports, diagnosis results, or optimization jobs.

All ownership checks must be enforced on the backend.

# 4. Model Management

### 4.1 Supported ML Tasks

- Classification
- Regression

### 4.2 Model Integration Methods

**A. File-Based Integration**

Support:
- `.pkl`
- `.joblib`

Users provide:
- Model name.
- Description.
- Model file.
- ML task.
- Algorithm.
- Reference dataset.
- Optional training dataset.
- Target column where applicable.
- Feature columns and schema.
- Preprocessing information where required.

**B. REST API-Based Integration**

Users provide:
- Model name.
- Description.
- API endpoint.
- HTTP method.
- Authentication details.
- ML task.
- Input schema.
- Output schema.
- Reference dataset.
- Optional training dataset.

API credentials must be stored securely on the backend.

### 4.3 Model Integration Testing

Before registration:

For uploaded models:
- Validate file format.
- Test model loading.
- Generate a sample prediction.

For API models:
- Test endpoint connectivity.
- Validate authentication.
- Send a sample prediction request.
- Validate the response structure.

### 4.4 Model Configuration

Users can edit:
- Model name and description.
- API endpoint and credentials.
- Input/output schemas.
- Monitoring thresholds.
- Monitoring trigger settings.

Changes must be recorded in activity history.

### 4.5 Model Deletion

- Users can delete their own models.
- Confirmation is required.
- Associated resources must be handled according to the deletion policy.
- No archive functionality in the initial version.

# 5. Dataset Management

### 5.1 Supported Dataset Types

**Reference Dataset – Mandatory**

Used as the baseline for data drift detection and comparison.

**Training Dataset – Optional**

Used for retraining and optimization.

**Incoming Dataset**

Contains new production data used for monitoring.

### 5.2 Dataset Features

- CSV upload.
- Maximum upload size: 100 MB.
- Dataset preview.
- Column and data-type detection.
- Dataset structure validation.
- Missing-value detection.
- Dataset versioning.
- Dataset upload history.
- Dataset reuse across the user's models.
- Dataset search and filtering.
- Dataset deletion.

### 5.3 Dataset Versioning

New uploads create new versions instead of overwriting existing files.

Historical versions must remain available.

Users can select the appropriate dataset version for monitoring or optimization.

### 5.4 Dataset Deletion

- Users can delete their own datasets.
- Prevent deletion during active jobs.
- Warn when historical reports or models reference the dataset.
- Require confirmation.

# 6. Model Health Monitoring

### 6.1 Monitoring Categories

**A. Data Monitoring**

Detect:
- Data drift.
- Missing values.
- Invalid values.
- Duplicate records.
- Outliers and noise.
- Feature/schema changes.
- Prediction distribution shifts.
- Class distribution changes when labels are available.

**B. Performance Monitoring**

Evaluate:
- Accuracy.
- Precision.
- Recall.
- F1-score.
- ROC-AUC where applicable.
- MAE.
- MSE.
- RMSE.
- R².

Classification and regression metrics will be selected according to the model's task.

Actual labels are required for meaningful performance evaluation.

If labels are unavailable, performance must be displayed as "Not Evaluated".

**C. Prediction and API Monitoring**

Monitor:
- Prediction distribution.
- API failures.
- Response latency.
- Prediction errors.
- Endpoint availability.

### 6.2 Monitoring Data Collection

Support two methods:

1. CSV-based batch monitoring.
2. Production Data Integration API.

The integration API can receive:
- Input features.
- Model predictions.
- Actual labels when they become available.

The platform must support delayed actual-label collection and matching labels to earlier predictions.

### 6.3 Monitoring Triggers

Users can configure triggers independently for each model.

Supported triggers:
- CSV upload-triggered.
- Scheduled monitoring.
- Manual monitoring.
- Production API/new-record-triggered monitoring.

Multiple triggers can be enabled simultaneously.

### 6.4 Health Status

Three health statuses:

- Healthy.
- Warning.
- Critical.

The platform provides default thresholds, and users can customize thresholds for individual models.

Health assessment considers data drift, data quality, prediction behaviour, and performance when labels are available.

The platform must not assume a model is performing well simply because actual labels are unavailable.

# 7. Degradation Diagnosis

Diagnosis runs automatically after successful monitoring.

Users can also manually rerun diagnosis.

### 7.1 Possible Degradation Causes

1. Data Drift.
2. Concept Drift.
3. Data Quality Issues.
4. Class Imbalance.
5. Outdated Training Data.
6. Feature Changes.
7. Overfitting.
8. Underfitting.

### 7.2 Diagnosis Output

For each detected issue, display:
- Issue name.
- Explanation.
- Supporting evidence.
- Affected features or metrics.
- Severity.
- Possible corrective action.

Diagnosis must distinguish confirmed observations from possible causes.

For example, concept drift cannot be established from input distributions alone; actual labels are needed to evaluate changes in the feature-target relationship.

# 8. Recommendation Engine

Generate three categories of recommendations.

### 8.1 Data-Related Recommendations
- Handle missing values.
- Remove duplicates.
- Clean invalid records.
- Investigate data drift.
- Review feature changes.

### 8.2 Model-Related Recommendations
- Retrain the existing algorithm.
- Explore alternative algorithms.
- Tune hyperparameters.
- Address overfitting or underfitting.

### 8.3 Monitoring-Related Recommendations
- Increase monitoring frequency.
- Collect actual labels.
- Investigate API failures.

Users can:
- Accept recommendations.
- Reject recommendations.
- Mark recommendations for later.

# 9. Human-in-the-Loop Optimization

Optimization is optional.

It is available only when sufficient training data and compatible model execution resources are available.

### 9.1 Algorithm Selection

Support:
- Automatic algorithm recommendations.
- Manual algorithm selection.

Users can:
- Accept suggested algorithms.
- Remove suggested algorithms.
- Add other algorithms.
- Approve the final algorithm list.

Only approved algorithms will be trained.

### 9.2 Retraining

Users can choose to:
- Retrain using the existing algorithm.
- Try alternative algorithms.
- Apply recommended improvements.

Retraining must never automatically overwrite the active production model.

### 9.3 Candidate Evaluation

Evaluate candidate models using task-appropriate metrics.

Compare:
- Existing active model.
- Newly trained candidate models.

### 9.4 Model Promotion

The user makes the final decision.

Available actions:
- Approve promotion.
- Reject candidate.
- Retain existing model.

Model versioning and rollback must be supported.

External deployment requires compatible deployment integration and user authorization. Otherwise, candidates can be exported for separate deployment.

# 10. Model Version Management

Maintain:
- Model version number.
- Model artifact or endpoint reference.
- Creation timestamp.
- Algorithm information.
- Evaluation metrics.
- Version status.
- Promotion history.

Users can:
- View model versions.
- Compare versions.
- Promote approved candidates.
- Roll back to previous versions.

# 11. Dashboard

A predefined dashboard will be provided.

It will display:

1. Total registered models.
2. Healthy model count.
3. Warning model count.
4. Critical model count.
5. Recent monitoring activities.
6. Model health overview.
7. Recent alerts and notifications.
8. Pending approvals.
9. Recent diagnosis reports.

Dashboard data must be restricted to the authenticated user.

# 12. Model Details Page

Each model will have the following sections:

1. Overview.
2. Monitoring.
3. Predictions.
4. Diagnosis.
5. Recommendations.
6. Datasets.
7. Optimization.
8. Model Versions.
9. Activity History.

# 13. Reporting

### 13.1 Model Health Reports

Generate a report automatically after every successful monitoring run.

Reports include:
- Model information.
- Overall health score/status.
- Data quality results.
- Data drift results.
- Performance metrics when labels are available.
- Prediction monitoring results.
- Degradation diagnosis.
- Recommendations.
- Monitoring history.

### 13.2 Report Features

- Historical report storage.
- Interactive charts.
- Metric comparisons.
- PDF export.
- Owner-only access.

No separate date-range consolidated reports in the initial version.

### 13.3 Historical Report Comparison

Users can select two or more reports belonging to the same model.

Compare:
- Health scores and statuses.
- Data drift.
- Affected features.
- Data quality issues.
- Performance metrics when available.

The comparison should help users understand whether model health is improving or deteriorating.

# 14. Notifications

Only in-app notifications will be supported initially.

Notification events:
- Data drift detected.
- Data quality issues.
- Performance decrease.
- API connection failure.
- Monitoring job failure.
- Critical model health.
- Approval required.
- Optimization completed.

Features:
- Notification bell.
- Unread count.
- Mark as read.
- Mark all as read.
- Notification history.
- Navigation to related model or report.

# 15. Monitoring Job Management

Monitoring runs execute in the background.

### 15.1 Job Status

- Pending.
- Running.
- Completed.
- Failed.
- Cancelled.

### 15.2 Job Information

Each job stores:
- Job ID.
- Model ID.
- Trigger type.
- Dataset/batch ID.
- Execution status.
- Start time.
- Completion time.
- Error details.
- Associated report.

### 15.3 Job Failure Handling

- Display failure reason.
- Allow manual retry.
- No automatic retry.
- Record retry history.

### 15.4 Job Cancellation

Users can cancel:
- Pending jobs.
- Running jobs.

Completed, failed, and cancelled jobs cannot be cancelled again.

Cancelled jobs do not generate completed monitoring reports.

# 16. API Connectivity Monitoring

Registered API endpoints will receive periodic lightweight connectivity checks, independently of full monitoring runs.

Check:
- Endpoint availability.
- Authentication failures.
- Response status.
- Response latency.

Connectivity failures generate in-app notifications.

# 17. Search and Filtering

### Models

Search by:
- Model name.

Filter by:
- ML task.
- Integration type.
- Health status.

### Datasets

Search by:
- Dataset name.

Filter by:
- Reference dataset.
- Training dataset.
- Incoming dataset.

No activity history filters will be implemented.

# 18. Activity Logs

Maintain a record of important user actions:

- Model registration and updates.
- Dataset uploads and version changes.
- Monitoring executions.
- Monitoring cancellations.
- Diagnosis activities.
- Recommendation decisions.
- Retraining approvals and rejections.
- Model promotion and rollback.
- Model and dataset deletion.

Each record should contain a timestamp and relevant action details.

Users can access only their own activity history.

# 19. Security Requirements

- JWT authentication.
- Backend-enforced user-level resource isolation.
- Secure model and dataset storage.
- Encrypted API credentials.
- No exposure of API keys in frontend responses.
- HTTPS communication.
- API endpoint validation and SSRF protection.
- Restricted file access.
- Input validation.
- Secure error handling.
- Isolated handling of uploaded model artifacts.

Pickle and Joblib files must be treated as potentially unsafe because loading untrusted serialized files can execute malicious code.

# 20. Non-Functional Requirements

### Performance
- Monitoring should execute in the background.
- Dashboard should remain responsive during long-running jobs.
- Dataset processing should respect configured upload limits.

### Reliability
- Preserve monitoring history.
- Record job failures.
- Support manual retries.
- Prevent accidental replacement of active models.

### Scalability
- Support multiple authenticated users.
- Support multiple registered models per user.
- Allow background processing.

### Usability
- Clear dashboard.
- Understandable health indicators.
- Clear error messages.
- Simple approval workflow.
- Visual monitoring reports.

### Maintainability
- Modular backend architecture.
- Reusable monitoring components.
- Centralized configuration.
- Versioned model and dataset records.

# 21. Initial Project Limitations

The initial version will not include:

- Development of original ML models as a prerequisite.
- Automatic replacement of production models.
- Automatic retraining without user approval.
- Email or SMS notifications.
- Customizable dashboard layouts.
- Admin role.
- Model archiving.
- Activity history filters.
- Consolidated date-range reports.
- Automatic retry of failed monitoring jobs.

# 22. Expected Outcome

The final system will provide a unified platform for registering, monitoring, diagnosing, and improving existing machine learning models.

It will automate routine monitoring and diagnostic tasks while preserving human control over retraining, optimization, and model promotion.

The platform aims to reduce model maintenance effort, improve visibility into model health, and support reliable ML model lifecycle management.

Finalized Technology Stack
Component	Technology
Frontend	React.js
Build Tool	Vite
Styling	CSS3
API Communication	Axios
Charts	Recharts
Backend	FastAPI
Database	PostgreSQL
ORM	SQLAlchemy
Migrations	Alembic
Authentication	JWT + Argon2
ML Libraries	Scikit-learn, Pandas, NumPy, SciPy, XGBoost
Drift Detection	Evidently AI
Background Processing	Celery
Message Broker	Redis
Experiment Tracking	MLflow
Hyperparameter Optimization	Optuna
File Storage	Local Filesystem
External API Client	HTTPX