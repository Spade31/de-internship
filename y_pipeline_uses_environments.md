# Why Data Pipelines Use Core Python Libraries

---

* Data engineering pipelines use specialized libraries to automate the Extract, Transform, Load, and Store (ETL) lifecycle.
* **`requests`** handles the **Extract** stage by fetching raw data payloads from external REST APIs and web services over HTTP.
* It simplifies network calls with automatic JSON parsing, authentication handling, and built-in HTTP error checking (`raise_for_status()`).
* **`pandas`** drives the **Transform** stage by converting raw, unorganized data into structured, tabular in-memory DataFrames.
* It provides fast vectorized operations to clean missing values, enforce correct data types, filter bad records, and calculate aggregate metrics.
* **`psycopg2-binary`** handles the **Load** stage by providing a robust PostgreSQL driver to connect Python directly to relational databases.
* It ensures reliable database operations through safe parameterized SQL queries, transaction management (`commit`/`rollback`), and bulk data inserts.
* **`boto3`** provides the **Cloud Storage** integration as the official AWS SDK to interact programmatically with cloud services.
* It automates uploading, downloading, and archiving raw files and processed Parquet datasets directly in Amazon S3 data lakes.