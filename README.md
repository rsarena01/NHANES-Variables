# NHANES Variable Database

## Overview

This project provides a structured and searchable local SQLite database for the public **National Health and Nutrition Examination Survey (NHANES)** metadata. The goal is to improve visibility into NHANES variables by consolidating and deduplicating metadata across survey cycles, files, and components.

The database captures:

- Variable codes
- Variable descriptions
- Survey components
- Survey cycles
- File names
- Data file URLs

Supported NHANES components include:

- Dietary
- Laboratory
- Examination
- Questionnaire

---

## Project Goals

NHANES metadata is distributed across many HTML documentation pages and data files. Variables often:

- appear in multiple files
- span multiple survey cycles
- exist in different components
- contain slightly different descriptions over time

This project normalizes these relationships into a relational SQLite database to support:

- metadata exploration
- variable discovery
- longitudinal analysis
- full-text search
- reproducible local querying

---

## Data Extraction Pipeline

The extraction pipeline uses:

- `requests` for web retrieval
- `BeautifulSoup` for HTML parsing
- `pandas` for staging and transformation
- `sqlite3` for database storage
- `diskcache` for request caching
- `concurrent.futures` for parallel execution

### Extraction Workflow

1. Query NHANES metadata pages for each:
   - component
   - survey cycle

2. Parse:
   - documentation pages
   - associated data file URLs
   - variable metadata

3. Build a normalized staging DataFrame where each row represents a unique combination of:
   - variable
   - variable description
   - file
   - component
   - cycle

4. Load staged data into a relational SQLite database.

The staged dataset currently contains approximately **28,230 variable-file-cycle relationships**.

---

## Project Structure

### `new_db.py`

Creates the SQLite database schema and initializes all relational tables and indexes.

### `extract_vars.py`

Runs the extraction pipeline and builds the staging DataFrame using helper functions from `utils.py`.

### `populate_db.py`

Migrates staged data into the normalized relational database structure.

### `utils.py`

Contains reusable utilities for:

- HTTP requests
- caching
- parsing
- concurrency
- task orchestration

### `demo.ipynb`

Demonstrates how to:

- connect to the database
- execute common queries
- perform full-text searches
- inspect variable relationships

---

# Database Design

## Core Relational Rules

### Variable Relationships

A variable is defined by its **file instance**:

```text
file instance = file + cycle + component
```

The following relationships were identified:

1. A variable code can appear in multiple files.
2. A variable code can appear in multiple cycles.
3. A variable code can appear in multiple survey components.
4. Variable descriptions may differ between file instances.

### File Relationships

A file instance is defined by:

```text
cycle + component
```

Additional observations:

5. A file may appear in different components.
6. A file may appear in different cycles.
7. Each file has an associated NHANES data file URL.

### Independent Entities

The following entities are independently normalized:

- Variables
- Files
- Cycles
- Components

---

## Database Schema

### Variables

Stores unique variable codes.

| Column | Description |
|---|---|
| variable_id | Primary key |
| variable_code | NHANES variable code |

---

### Files

Stores unique NHANES file names.

| Column | Description |
|---|---|
| file_id | Primary key |
| file_name | NHANES file name |

---

### Cycles

Stores survey cycle metadata.

| Column | Description |
|---|---|
| cycle_id | Primary key |
| cycle_label | Survey cycle label |
| begin_year | Beginning survey year |
| end_year | Ending survey year |

---

### Components

Stores survey component metadata.

| Column | Description |
|---|---|
| component_id | Primary key |
| component_name | Component name |

---

### File Instances

Defines unique file occurrences by cycle and component.

| Column | Description |
|---|---|
| file_instance_id | Primary key |
| file_id | Foreign key to files |
| component_id | Foreign key to components |
| cycle_id | Foreign key to cycles |
| data_url | NHANES data file URL |

---

### Variable File Instances

Bridge table connecting variables to file instances.

| Column | Description |
|---|---|
| variable_instance_id | Primary key |
| variable_id | Foreign key to variables |
| file_instance_id | Foreign key to file_instances |
| variable_description | Variable description |

---

# Full-Text Search (FTS5)

A virtual SQLite FTS5 table is included to optimize text-based lookup of variables by description.

This enables efficient substring and keyword search functionality such as:

```sql
SELECT *
FROM search_variables
WHERE search_variables MATCH 'glucose';
```

The FTS table supports:

- keyword search
- prefix search
- rapid metadata discovery

---

# Indexing Strategy

Indexes are implemented after bulk loading to optimize query performance.

Current indexes include:

| Index | Purpose |
|---|---|
| variable_code_idx | Fast variable code lookup |
| variable_id_idx | Optimizes joins on variable relationships |
| file_instance_id_idx | Optimizes joins on file instance relationships |

---

# Example Queries

## Retrieve Variable Metadata

```sql
SELECT DISTINCT
    v.variable_code,
    vfi.variable_description,
    f.file_name,
    c.component_name,
    cy.cycle_label
FROM variables v
JOIN variable_file_instances vfi
    ON v.variable_id = vfi.variable_id
JOIN file_instances fi
    ON vfi.file_instance_id = fi.file_instance_id
JOIN files f
    ON fi.file_id = f.file_id
JOIN components c
    ON fi.component_id = c.component_id
JOIN cycles cy
    ON fi.cycle_id = cy.cycle_id
WHERE v.variable_code = 'LBXGLU';
```

---

## Count Survey Cycles Per Variable

```sql
SELECT
    v.variable_code,
    COUNT(DISTINCT cy.cycle_id) AS cycle_count
FROM variables v
JOIN variable_file_instances vfi
    ON v.variable_id = vfi.variable_id
JOIN file_instances fi
    ON vfi.file_instance_id = fi.file_instance_id
JOIN cycles cy
    ON fi.cycle_id = cy.cycle_id
GROUP BY v.variable_code;
```

---

# Requirements

Minimal required packages:

```txt
beautifulsoup4
diskcache
lxml
pandas
requests
```

Install dependencies:

```bash
pip install -r requirements.txt
```

---

# Future Improvements

Potential future enhancements include:

- automated update pipeline
- API layer for variable search
- web interface for metadata exploration
- integration with NHANES XPT ingestion
- variable lineage tracking across survey cycles

---

# License

This project uses publicly available NHANES metadata provided by the CDC.

NHANES website:
https://wwwn.cdc.gov/nchs/nhanes/
