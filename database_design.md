Predictive MLOps — Database Design
1. Purpose
This document describes the proposed PostgreSQL database design for the Predictive MLOps platform. The platform monitors existing machine-learning models, detects possible degradation, diagnoses likely causes, recommends corrective actions, and optionally supports model optimization through a human-approved workflow.

The database design covers 21 tables, their columns, relationships, constraints, ownership rules, and deletion behaviour.
2. Database Design Principles
- Database: PostgreSQL
- Primary identifiers: UUID
- Timestamps: TIMESTAMPTZ
- Flexible structured data: JSONB
- File storage: Local filesystem initially; PostgreSQL stores file paths and metadata, not file contents.
- User isolation: Every user may access only their own models, model files, datasets, monitoring records, reports, predictions, jobs, and notifications.
- Versioning: New model or dataset uploads create new versions; previous versions are not overwritten.
- Human approval: Candidate models do not replace active models without the required user approval.
- Delayed labels: Prediction records can be created before actual labels are known. Actual labels are attached later using the prediction record UUID.
gen_random_uuid() can be used as the UUID default in PostgreSQL. The application may also generate UUIDs before insertion.
3. Table Definitions
Column constraints use the following abbreviations:
- PK: Primary key
- FK: Foreign key
- NN: NOT NULL
- UQ: UNIQUE
- Default: Database default value
3.1 users
Stores registered platform users.
Column	PostgreSQL type	Constraints	Description
id	UUID	PK, default gen_random_uuid()	Unique user ID
username	VARCHAR(100)	NN, UQ	Login/display username
email	VARCHAR(255)	NN, UQ	User email address
password_hash	VARCHAR(255)	NN	Argon2 password hash
is_active	BOOLEAN	NN, default TRUE	Whether the account is active
created_at	TIMESTAMPTZ	NN, default NOW()	Account creation time
updated_at	TIMESTAMPTZ	NN, default NOW()	Last account update time
3.2 models
Stores registered ML model details. The model artifact itself is stored on the filesystem; its path is stored in model_versions.
Column	PostgreSQL type	Constraints	Description
id	UUID	PK, default gen_random_uuid()	Unique model ID
user_id	UUID	FK → users.id, NN	Owner of the model
name	VARCHAR(150)	NN	Model name
description	TEXT	Nullable	Model description
integration_type	VARCHAR(20)	NN; file or api	How the platform accesses the model
ml_task	VARCHAR(30)	NN; classification or regression	ML task
algorithm	VARCHAR(100)	Nullable	Algorithm name, if known
api_endpoint	TEXT	Nullable	External prediction endpoint for API integration
http_method	VARCHAR(10)	Nullable	HTTP method used by the prediction endpoint
input_schema	JSONB	NN	Expected model input structure
output_schema	JSONB	NN	Expected prediction output structure
preprocessing_config	JSONB	Nullable	Model-level/default preprocessing configuration, if applicable
current_version_id	UUID	FK → model_versions.id, nullable	Currently active model version
registration_status	VARCHAR(20)	NN, default Pending	Pending, Active, or Failed
health_status	VARCHAR(30)	NN, default Not Evaluated	Healthy, Warning, Critical, or Not Evaluated
created_at	TIMESTAMPTZ	NN, default NOW()	Registration time
updated_at	TIMESTAMPTZ	NN, default NOW()	Last update time
Conditional validation:
- For integration_type = 'file', a model artifact must be uploaded and validated; its path is held by a model-version record.
- For integration_type = 'api', api_endpoint and http_method must be provided.
- The reference dataset is associated through model_datasets, not directly through this table.
- input_schema and output_schema are required for both integration types.
- health_status begins as Not Evaluated; registration success does not imply predictive health.
3.3 model_credentials
Stores encrypted credentials used to authenticate requests to external model APIs.
Column	PostgreSQL type	Constraints	Description
id	UUID	PK, default gen_random_uuid()	Credential ID
model_id	UUID	FK → models.id, NN	Associated model
credential_name	VARCHAR(100)	NN	Friendly credential identifier
auth_type	VARCHAR(30)	NN	Authentication type, such as API key, Bearer token, or Basic Auth
header_name	VARCHAR(100)	Nullable	HTTP header name, such as Authorization or x-api-key
encrypted_secret	TEXT	NN	Encrypted secret value
created_at	TIMESTAMPTZ	NN, default NOW()	Creation time
updated_at	TIMESTAMPTZ	NN, default NOW()	Last update time
A model may have multiple credentials. Credentials are optional when the endpoint requires no authentication. Secrets must never be returned to the frontend or written to application logs.
3.4 model_versions
Stores model version history, including uploaded artifacts and candidate versions produced by optimization.
Column	PostgreSQL type	Constraints	Description
id	UUID	PK, default gen_random_uuid()	Model version ID
model_id	UUID	FK → models.id, NN	Parent model
version_number	INTEGER	NN, greater than 0	Sequential version number within a model
version_name	VARCHAR(100)	Nullable	Friendly version label
algorithm	VARCHAR(100)	Nullable	Algorithm used by this version
model_file_path	TEXT	Nullable	Filesystem path to the model artifact; nullable for API-only versions
preprocessing_config	JSONB	Nullable	Preprocessing configuration for this version
metrics	JSONB	Nullable	Evaluation metrics for this version
version_status	VARCHAR(20)	NN	Candidate, Active, or Rejected
created_at	TIMESTAMPTZ	NN, default NOW()	Version creation time
promoted_at	TIMESTAMPTZ	Nullable	Time the version became active
Unique constraint: UNIQUE(model_id, version_number). Enforce at most one active version per model, for example with a partial unique index on model_id where version_status = 'Active'. The model's current_version_id identifies its active version. The circular reference between models and model_versions should be added in a later migration step after both tables exist.
3.5 datasets
Stores logical dataset records owned by users. Individual uploaded files and their metadata are stored in dataset_versions.
Column	PostgreSQL type	Constraints	Description
id	UUID	PK, default gen_random_uuid()	Dataset ID
user_id	UUID	FK → users.id, NN	Dataset owner
name	VARCHAR(150)	NN	Dataset name
description	TEXT	Nullable	Dataset description
created_at	TIMESTAMPTZ	NN, default NOW()	Creation time
updated_at	TIMESTAMPTZ	NN, default NOW()	Last update time
Reference and Training purposes are assigned through model_datasets. Incoming production data is tracked separately through incoming_batches.
3.6 dataset_versions
Stores metadata and filesystem locations for uploaded CSV versions.
Column	PostgreSQL type	Constraints	Description
id	UUID	PK, default gen_random_uuid()	Dataset version ID
dataset_id	UUID	FK → datasets.id, NN	Parent dataset
version_number	INTEGER	NN, greater than 0	Version number within the dataset
file_path	TEXT	NN	Filesystem path to the CSV
file_size	BIGINT	NN, greater than 0	File size in bytes
row_count	BIGINT	NN, default/derived by system	Number of data rows
column_count	INTEGER	NN, greater than 0	Number of columns
schema_info	JSONB	NN	Column names and detected data types
target_column	VARCHAR(150)	Nullable	Target/label column, when applicable
uploaded_by	UUID	FK → users.id, NN	User who uploaded the file
uploaded_at	TIMESTAMPTZ	NN, default NOW()	Upload time
Unique constraint: UNIQUE(dataset_id, version_number). The system calculates row and column counts; users do not manually enter them. Initial upload limit: 100 MB.
3.7 model_datasets
Junction table associating models with selected dataset versions.
Column	PostgreSQL type	Constraints	Description
id	UUID	PK, default gen_random_uuid()	Association ID
model_id	UUID	FK → models.id, NN	Associated model
dataset_id	UUID	FK → datasets.id, NN	Logical dataset
dataset_version_id	UUID	FK → dataset_versions.id, NN	Selected dataset version
purpose	VARCHAR(20)	NN; Reference or Training	How the model uses the dataset
target_column	VARCHAR(150)	Nullable	Target column selected for this model association
assigned_at	TIMESTAMPTZ	NN, default NOW()	Association time
Unique constraint: UNIQUE(model_id, dataset_version_id, purpose). Validate that the selected dataset version belongs to the specified dataset and that both dataset and model belong to the current user. Incoming batches are not assigned through this table.
3.8 monitoring_configs
Stores one monitoring configuration per model.
Column	PostgreSQL type	Constraints	Description
id	UUID	PK, default gen_random_uuid()	Configuration ID
model_id	UUID	FK → models.id, NN, UQ	Model with this configuration
enable_csv_trigger	BOOLEAN	NN, default FALSE	Trigger monitoring after CSV upload
enable_schedule	BOOLEAN	NN, default FALSE	Enable scheduled monitoring
schedule_frequency	VARCHAR(30)	Nullable	Schedule frequency, such as daily or weekly
enable_manual_trigger	BOOLEAN	NN, default TRUE	Allow manual monitoring
enable_production_api_trigger	BOOLEAN	NN, default FALSE	Trigger monitoring when production records arrive through the integration API
thresholds	JSONB	NN	Per-model monitoring thresholds
is_active	BOOLEAN	NN, default TRUE	Whether automatic configuration is active
created_at	TIMESTAMPTZ	NN, default NOW()	Creation time
updated_at	TIMESTAMPTZ	NN, default NOW()	Last update time
The production API trigger concerns how production data reaches the monitoring platform; it is not limited to API-integrated models. It can be enabled for either file-based or API-based model integrations. Boolean trigger settings are non-null and default to false where appropriate. Validate that a schedule is supplied when scheduling is enabled.
3.9 monitoring_jobs
Tracks each monitoring execution.
Column	PostgreSQL type	Constraints	Description
id	UUID	PK, default gen_random_uuid()	Monitoring job ID
model_id	UUID	FK → models.id, NN	Model being monitored
dataset_version_id	UUID	FK → dataset_versions.id, nullable	Dataset version used for CSV-based monitoring
incoming_batch_id	UUID	FK → incoming_batches.id, nullable	Production batch being monitored
trigger_type	VARCHAR(30)	NN	CSV Upload, Scheduled, Manual, or Production API
celery_task_id	VARCHAR(255)	Nullable	Celery task identifier
status	VARCHAR(20)	NN, default Pending	Pending, Running, Completed, Failed, or Cancelled
total_records	BIGINT	Nullable	Total records selected for processing
processed_records	BIGINT	NN, default 0	Number of records processed
started_at	TIMESTAMPTZ	Nullable	Execution start time
completed_at	TIMESTAMPTZ	Nullable	Execution end time
error_message	TEXT	Nullable	Failure details
created_at	TIMESTAMPTZ	NN, default NOW()	Job creation time
A job may use a dataset version, an incoming batch, or an applicable monitoring source without either reference. Validate source combinations in application logic. PostgreSQL stores job history; Redis is used as the Celery broker, not as the durable job-history store.
3.10 monitoring_results
Stores findings from a successful monitoring job.
Column	PostgreSQL type	Constraints	Description
id	UUID	PK, default gen_random_uuid()	Monitoring result ID
monitoring_job_id	UUID	FK → monitoring_jobs.id, NN, UQ	Associated job; at most one result per job
model_id	UUID	FK → models.id, NN	Monitored model
health_score	NUMERIC(5,2)	Nullable, between 0 and 100 when present	Overall health score
health_status	VARCHAR(20)	NN	Healthy, Warning, or Critical
data_drift_detected	BOOLEAN	NN, default FALSE	Whether data drift was detected
data_drift_details	JSONB	Nullable	Drift metrics and affected features
data_quality_details	JSONB	Nullable	Missing values, invalid values, duplicates, outliers, and related findings
performance_metrics	JSONB	Nullable	Metrics calculated when actual labels are available
prediction_details	JSONB	Nullable	Prediction distribution and statistics
api_metrics	JSONB	Nullable	API latency, failures, and response information
performance_status	VARCHAR(20)	NN, default Not Evaluated	Evaluated or Not Evaluated
total_records	BIGINT	NN	Number of monitored records
created_at	TIMESTAMPTZ	NN, default NOW()	Result creation time
A missing actual label means performance is Not Evaluated, not that performance is healthy. A result is created only for a successfully completed monitoring job.
3.11 diagnosis_results
Stores automatic or manually rerun diagnosis findings for monitoring results.
Column	PostgreSQL type	Constraints	Description
id	UUID	PK, default gen_random_uuid()	Diagnosis ID
monitoring_result_id	UUID	FK → monitoring_results.id, NN	Monitoring result being diagnosed
model_id	UUID	FK → models.id, NN	Associated model
diagnosis_status	VARCHAR(20)	NN	In Progress, Completed, or Failed
detected_issues	JSONB	NN	Possible degradation causes and details
severity	VARCHAR(20)	NN	Low, Medium, High, or Critical
evidence	JSONB	Nullable	Evidence supporting findings
limitations	JSONB	Nullable	Missing information and diagnostic limitations
diagnosis_summary	TEXT	Nullable	Human-readable summary
created_at	TIMESTAMPTZ	NN, default NOW()	Diagnosis time
Multiple diagnosis records may reference one monitoring result to support manual reruns. Diagnosis should distinguish observed signals from possible causes and should record limitations when labels or other evidence are unavailable.
3.12 recommendations
Stores corrective recommendations generated from diagnosis.
Column	PostgreSQL type	Constraints	Description
id	UUID	PK, default gen_random_uuid()	Recommendation ID
diagnosis_result_id	UUID	FK → diagnosis_results.id, NN	Source diagnosis
model_id	UUID	FK → models.id, NN	Associated model
recommendation_type	VARCHAR(30)	NN	Data-related, Model-related, or Monitoring-related
title	VARCHAR(200)	NN	Recommendation title
description	TEXT	NN	Explanation
suggested_action	TEXT	NN	Suggested corrective action
priority	VARCHAR(20)	NN	Low, Medium, High, or Critical
status	VARCHAR(20)	NN, default Pending	Pending, Accepted, Rejected, or Later
reviewed_at	TIMESTAMPTZ	Nullable	Time the user reviewed it
created_at	TIMESTAMPTZ	NN, default NOW()	Creation time
Accepting a recommendation does not by itself authorize retraining, promotion, or external deployment; the relevant approval workflow still applies.
3.13 prediction_records
Stores individual production predictions and supports delayed actual-label submission.
Column	PostgreSQL type	Constraints	Description
id	UUID	PK, default gen_random_uuid()	Prediction Record ID sent back when submitting the actual label
model_id	UUID	FK → models.id, NN	Model that generated the prediction
model_version_id	UUID	FK → model_versions.id, nullable	Model version used
incoming_batch_id	UUID	FK → incoming_batches.id, nullable	Associated incoming batch
input_features	JSONB	NN	Input features
prediction	JSONB	NN	Model prediction
actual_label	JSONB	Nullable	Actual outcome, when received
label_status	VARCHAR(20)	NN, default Pending	Pending or Received
predicted_at	TIMESTAMPTZ	NN	Prediction time
actual_label_received_at	TIMESTAMPTZ	Nullable	Actual-label arrival time
created_at	TIMESTAMPTZ	NN, default NOW()	Record creation time
Validate that label_status = 'Received' when an actual label is present and Pending when it is absent. Actual labels are matched by the prediction record UUID. A received label must not be silently overwritten.
3.14 incoming_batches
Groups production or CSV incoming records for tracking and monitoring.
Column	PostgreSQL type	Constraints	Description
id	UUID	PK, default gen_random_uuid()	Incoming batch ID
model_id	UUID	FK → models.id, NN	Associated model
dataset_version_id	UUID	FK → dataset_versions.id, nullable	CSV dataset version, when applicable
batch_name	VARCHAR(150)	Nullable	Friendly batch name
source_type	VARCHAR(30)	NN	CSV Upload or Production API
total_records	BIGINT	NN, default 0	System-calculated number of records received
received_at	TIMESTAMPTZ	NN, default NOW()	Batch arrival time
status	VARCHAR(20)	NN, default Received	Received, Processing, Processed, or Failed
created_at	TIMESTAMPTZ	NN, default NOW()	Record creation time
The user does not manually enter total_records. The backend counts accepted records and updates the value. A batch belongs to one model and can have many prediction records.
3.15 optimization_jobs
Tracks a user-approved retraining or optimization operation.
Column	PostgreSQL type	Constraints	Description
id	UUID	PK, default gen_random_uuid()	Optimization job ID
model_id	UUID	FK → models.id, NN	Model being optimized
base_model_version_id	UUID	FK → model_versions.id, NN	Existing version used as baseline
training_dataset_version_id	UUID	FK → dataset_versions.id, nullable	Training dataset version, when platform-managed
job_name	VARCHAR(150)	NN	Job name
optimization_type	VARCHAR(30)	NN	Retraining, Algorithm Selection, or Hyperparameter Tuning
selected_algorithms	JSONB	NN	Exact user-approved algorithm list
status	VARCHAR(20)	NN, default Pending	Pending, Running, Completed, Failed, or Cancelled
approved_by	UUID	FK → users.id, nullable	User who approved the job
approved_at	TIMESTAMPTZ	Nullable	Approval time
started_at	TIMESTAMPTZ	Nullable	Execution start time
completed_at	TIMESTAMPTZ	Nullable	Execution end time
error_message	TEXT	Nullable	Error details
created_at	TIMESTAMPTZ	NN, default NOW()	Job creation time
The training dataset reference is nullable because an external provider may manage retraining. Optimization still requires a supported retraining resource or workflow. Only approved algorithms are executed.
3.16 experiments
Stores individual algorithm experiments executed as part of an optimization job.
Column	PostgreSQL type	Constraints	Description
id	UUID	PK, default gen_random_uuid()	Experiment ID
optimization_job_id	UUID	FK → optimization_jobs.id, NN	Parent optimization job
algorithm	VARCHAR(100)	NN	Algorithm evaluated
hyperparameters	JSONB	Nullable	Hyperparameters used
training_metrics	JSONB	Nullable	Training metrics
validation_metrics	JSONB	Nullable	Validation metrics
test_metrics	JSONB	Nullable	Test metrics
model_file_path	TEXT	Nullable	Candidate artifact path, if generated locally
experiment_status	VARCHAR(20)	NN	Pending, Running, Completed, or Failed
execution_time	NUMERIC(10,2)	Nullable	Execution duration in seconds
mlflow_run_id	VARCHAR(100)	Nullable	Corresponding MLflow run ID
resulting_model_version_id	UUID	FK → model_versions.id, nullable, UQ	Model version created by this experiment
created_at	TIMESTAMPTZ	NN, default NOW()	Experiment creation time
The unique constraint on resulting_model_version_id should allow multiple NULL values (the normal PostgreSQL unique-constraint behaviour). A completed experiment does not automatically promote its candidate model version.
3.17 reports
Stores one model health report for each successful monitoring execution.
Column	PostgreSQL type	Constraints	Description
id	UUID	PK, default gen_random_uuid()	Report ID
model_id	UUID	FK → models.id, NN	Associated model
monitoring_job_id	UUID	FK → monitoring_jobs.id, NN, UQ	Monitoring job that generated the report
monitoring_result_id	UUID	FK → monitoring_results.id, NN, UQ	Monitoring result included in the report
report_name	VARCHAR(200)	NN	Report title
report_type	VARCHAR(30)	NN	Report category, initially Model Health Report
report_data	JSONB	NN	Metrics, findings, and chart data
pdf_file_path	TEXT	Nullable	Filesystem path to generated PDF
generated_at	TIMESTAMPTZ	NN, default NOW()	Report generation time
Reports are generated after successful monitoring runs. Historical reports are retained for viewing and comparison. PDF files are stored on the filesystem.
3.18 notifications
Stores in-app notifications for users.
Column	PostgreSQL type	Constraints	Description
id	UUID	PK, default gen_random_uuid()	Notification ID
user_id	UUID	FK → users.id, NN	Notification recipient
model_id	UUID	FK → models.id, nullable	Related model, if applicable
notification_type	VARCHAR(50)	NN	Event category
title	VARCHAR(200)	NN	Notification heading
message	TEXT	NN	Notification text
severity	VARCHAR(20)	NN	Info, Warning, or Critical
is_read	BOOLEAN	NN, default FALSE	Read/unread status
related_entity_type	VARCHAR(50)	Nullable	Related entity type, such as report or job
related_entity_id	UUID	Nullable	Related entity ID
created_at	TIMESTAMPTZ	NN, default NOW()	Notification creation time
read_at	TIMESTAMPTZ	Nullable	Time marked as read
Notifications are in-app only in the initial project scope. Deleting a model deletes its associated operational notifications.
3.19 activity_logs
Stores an audit trail of important user actions.
Column	PostgreSQL type	Constraints	Description
id	UUID	PK, default gen_random_uuid()	Activity ID
user_id	UUID	FK → users.id, NN	User who performed the action
model_id	UUID	FK → models.id, nullable, ON DELETE SET NULL	Related model, if any
action_type	VARCHAR(50)	NN	Action category
entity_type	VARCHAR(50)	NN	Affected entity type
entity_id	UUID	Nullable	ID of the affected entity
description	TEXT	NN	Human-readable activity description
details	JSONB	Nullable	Additional action details
created_at	TIMESTAMPTZ	NN, default NOW()	Activity time
Activity logs are retained for audit when a model is deleted. The model foreign key is set to NULL rather than cascading the log deletion. No activity-history filters are included in the initial UI.
3.20 model_api_health_checks
Stores periodic connectivity checks for API-integrated models.
Column	PostgreSQL type	Constraints	Description
id	UUID	PK, default gen_random_uuid()	Health-check ID
model_id	UUID	FK → models.id, NN	Associated model
endpoint_available	BOOLEAN	NN	Whether the endpoint is reachable
http_status_code	INTEGER	Nullable	HTTP response status
response_time_ms	NUMERIC(10,2)	Nullable	Response time in milliseconds
connection_status	VARCHAR(30)	NN	Healthy, Unavailable, Authentication Failed, or Error
error_details	TEXT	Nullable	Error information
checked_at	TIMESTAMPTZ	NN, default NOW()	Check time
These checks run independently of full monitoring jobs. File-based models do not require external endpoint checks. Failures can create in-app notifications.
3.21 approval_requests
Stores human approval requests for optimization, algorithm selection, model promotion, and external deployment.
Column	PostgreSQL type	Constraints	Description
id	UUID	PK, default gen_random_uuid()	Approval request ID
requested_by	UUID	FK → users.id, NN	User requesting approval
decided_by	UUID	FK → users.id, nullable	User making the decision
model_id	UUID	FK → models.id, nullable, ON DELETE SET NULL	Related model
optimization_job_id	UUID	FK → optimization_jobs.id, nullable, ON DELETE SET NULL	Related optimization job
model_version_id	UUID	FK → model_versions.id, nullable, ON DELETE SET NULL	Candidate version, if applicable
approval_type	VARCHAR(40)	NN	Optimization, Algorithm Selection, Model Promotion, or External Deployment
status	VARCHAR(20)	NN, default Pending	Pending, Approved, or Rejected
comments	TEXT	Nullable	Decision comments
requested_at	TIMESTAMPTZ	NN, default NOW()	Request time
decided_at	TIMESTAMPTZ	Nullable	Decision time
Approval history is retained when related model/job/version records are deleted. Nullable foreign keys use ON DELETE SET NULL. Only an authorized owner may approve operations on their model.
4. Relationships Overview
User and model management
- users 1:M models
- users 1:M datasets
- users 1:M dataset_versions through uploaded_by
- users 1:M notifications
- users 1:M activity_logs
- users 1:M optimization_jobs through approved_by
- users 1:M approval_requests through requested_by and decided_by
- models 1:M model_credentials
- models 1:M model_versions
- models.current_version_id → model_versions.id
Dataset management
- datasets 1:M dataset_versions
- models 1:M model_datasets
- datasets 1:M model_datasets
- dataset_versions 1:M model_datasets
Monitoring and prediction records
- models 1:1 monitoring_configs
- models 1:M monitoring_jobs
- dataset_versions 1:M monitoring_jobs (optional job reference)
- incoming_batches 1:M monitoring_jobs (optional job reference)
- monitoring_jobs 1:1 monitoring_results
- monitoring_results 1:M diagnosis_results
- diagnosis_results 1:M recommendations
- monitoring_jobs 1:1 reports
- models 1:M incoming_batches
- dataset_versions 1:M incoming_batches (optional CSV reference)
- incoming_batches 1:M prediction_records
- models 1:M prediction_records
- model_versions 1:M prediction_records (optional version reference)
Optimization and experiments
- models 1:M optimization_jobs
- model_versions 1:M optimization_jobs through base_model_version_id
- dataset_versions 1:M optimization_jobs (optional training dataset)
- optimization_jobs 1:M experiments
- experiments 0:1 model_versions through resulting_model_version_id
Notifications, audit, health checks, approvals
- users 1:M notifications
- models 1:M notifications (optional)
- users 1:M activity_logs
- models 1:M activity_logs (optional; set NULL on model deletion)
- models 1:M model_api_health_checks
- users 1:M approval_requests as requester and decider
- models 1:M approval_requests (optional; set NULL on deletion)
- optimization_jobs 1:M approval_requests (optional; set NULL on deletion)
- model_versions 1:M approval_requests (optional; set NULL on deletion)
5. Unique Constraints
Table	Unique constraint
users	username, email
monitoring_configs	model_id
monitoring_results	monitoring_job_id
reports	monitoring_job_id, monitoring_result_id
model_versions	(model_id, version_number)
dataset_versions	(dataset_id, version_number)
model_datasets	(model_id, dataset_version_id, purpose)
model_credentials	(model_id, credential_name)
experiments	resulting_model_version_id when non-NULL
Additional partial unique index: at most one Active model version per model.
6. Indexing Plan
Primary-key and unique constraints create indexes automatically. Add indexes for common filters, joins, and chronological history queries:
Table	Suggested indexes
models	(user_id), (user_id, health_status), (user_id, name)
datasets	(user_id), (user_id, name)
dataset_versions	(dataset_id)
model_datasets	(model_id), (dataset_version_id)
monitoring_jobs	(model_id, created_at), (model_id, status)
monitoring_results	(model_id, created_at)
diagnosis_results	(model_id, created_at)
prediction_records	(model_id, predicted_at), (model_id, label_status)
incoming_batches	(model_id, received_at)
optimization_jobs	(model_id, created_at)
experiments	(optimization_job_id)
notifications	(user_id, is_read, created_at)
activity_logs	(user_id, created_at)
model_api_health_checks	(model_id, checked_at)
approval_requests	(requested_by, status), (model_id, status)
Review indexes against actual query patterns during implementation; avoid adding redundant indexes where a unique or composite index already serves the query.
7. Integrity and Validation Rules
The following rules should be enforced with PostgreSQL constraints where practical and with backend validation or transactions where cross-table/business logic is involved.
1. models.integration_type is file or api.
2. models.ml_task is classification or regression.
3. API models require an endpoint and HTTP method; file models require a validated artifact/version.
4. Registration status is Pending, Active, or Failed.
5. Model health is Healthy, Warning, Critical, or Not Evaluated.
6. Dataset and model version numbers are greater than zero.
7. Dataset file size is positive; the configured upload maximum is 100 MB.
8. Monitoring job status is Pending, Running, Completed, Failed, or Cancelled.
9. Monitoring trigger type is one of CSV Upload, Scheduled, Manual, or Production API.
10. Monitoring result health score, when present, is between 0 and 100.
11. Performance status is Evaluated or Not Evaluated.
12. A monitoring result is created only for a successful completed job.
13. Prediction label status must agree with whether actual_label is present.
14. A received actual label must not be silently overwritten.
15. Optimization job and experiment statuses must use their defined allowed values.
16. Recommendation status is Pending, Accepted, Rejected, or Later.
17. Approval status is Pending, Approved, or Rejected.
18. Only one model version can be active per model.
19. Candidate model versions are not promoted automatically.
20. Completed jobs must have a completion timestamp; failed/cancelled jobs must not produce successful monitoring results or reports.
21. Ownership of every related resource must be checked server-side. Where useful, composite foreign keys or other database constraints should reinforce ownership consistency.
22. updated_at should be maintained by application logic or a database trigger.
8. Deletion and Retention Rules
Model deletion
- Delete operational records that belong exclusively to the deleted model, including credentials, model versions, monitoring configuration, monitoring jobs/results, diagnosis results, recommendations, prediction records, incoming batches, optimization jobs/experiments, reports, and API health checks.
- Delete associated model artifact files from storage as part of a controlled cleanup process.
- Retain activity logs and approval history. Set their nullable model/job/version references to NULL as appropriate.
- Because approval and activity history must survive, do not cascade-delete those audit records.
Dataset deletion
- Delete dataset versions and their dataset associations when a dataset is deleted, subject to safety checks.
- Prevent deletion while an active job is using a dataset version.
- Warn the user when historical models or reports refer to the dataset.
- Apply the final retention policy consistently to files and database rows.
User deletion
- Use a controlled account-deletion process. Audit retention requirements must be considered before deleting or anonymizing user-owned records.
9. User Isolation and Security
- Every model, dataset, uploaded artifact, monitoring result, diagnosis, recommendation, prediction, report, optimization job, and notification is scoped to its owning user.
- Enforce ownership in backend queries and service methods; never rely only on frontend filtering.
- Verify ownership when linking a model to a dataset/version, submitting actual labels, requesting approval, or accessing a report/file.
- Store model artifacts and dataset files in user-isolated directories.
- Encrypt API credentials at rest; keep encryption keys outside the database.
- Do not expose secrets in API responses, logs, or error messages.
- Load user-uploaded pickle/joblib artifacts only in a restricted, isolated environment and only when trusted; deserialization can execute arbitrary code.
- Protect API endpoint calls against SSRF, enforce HTTPS where applicable, apply timeouts and response-size limits, and validate response schemas.
10. File Storage Responsibilities
PostgreSQL stores metadata and paths. Files are stored on the local filesystem initially.

Examples of stored files:
- Uploaded .pkl / .joblib model artifacts: path in model_versions.model_file_path.
- Uploaded CSV datasets: path in dataset_versions.file_path.
- Generated PDF reports: path in reports.pdf_file_path.
- Experiment candidate artifacts: path in experiments.model_file_path and/or the resulting model version path.
Storage paths should be generated by the backend and scoped by user, model/dataset, and version. Do not accept arbitrary filesystem paths from users.
11. Implementation Notes
- Use SQLAlchemy models to represent tables and relationships.
- Use Alembic for schema migrations.
- Create users, models, and model_versions carefully because models.current_version_id creates a circular reference; add the circular foreign key after the relevant tables exist.
- Use transactions for operations that update multiple related records, such as creating a model and its initial version or receiving a batch and its prediction records.
- Keep long-running monitoring and optimization work in Celery workers. Redis is the broker; PostgreSQL remains the durable source of job and result history.
- Add database checks for simple allowed values and numeric ranges. Use backend validation for rules that depend on multiple tables or workflow state.
- Review this design during implementation and record any approved schema changes in Alembic migrations.
12. Scope Reminder
The platform monitors existing ML models; it does not require users to build a new model from scratch. Monitoring is available when the required model integration and mandatory reference dataset are supplied. Training data is optional and is needed only for platform-managed optimization/retraining. Actual labels may arrive later; without labels, predictive performance must be shown as Not Evaluated.