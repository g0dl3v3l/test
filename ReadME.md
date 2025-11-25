
# 📘 User Manual


## Table of Contents

1. **Introduction**
2. **How to Run**

   * Clone the Repository
   * Run the Backend
   * Run the Frontend
3. **Overview Page**

   * Dashboard Tab
   * Train Tab
   * Graphs and Anomalies Tab
4. **Per Pod View Page**

   * Header Section
   * Top Episodes Table
   * Per-Episode Section
   * Graphs Section
5. **Code Description (APIs & Underlying Methods)**
6. **Glossary**
7. **Contact & Support**

---


## 1. Introduction

This manual describes the anomaly detection and visualization system for Kubernetes clusters. It explains the **UI features**, **workflow**, and **code structure**, enabling engineers, operators, and stakeholders to use and extend the product effectively.

Cross-references are provided between **features** and the **Code Description section** so that readers can easily map **UI behavior ↔ backend methods / API endpoints / file locations**.

---

## 2. Overview Page

The **Overview Page** serves as the entry point of the application and contains three primary tabs at the top:

* **Dashboard** (default tab)
* **Train**
* **Graphs and Anomalies**

### 2.1 Dashboard Tab (Default)

Within the **Dashboard** tab, the following elements are available:

#### 1. Action Buttons

* **Simulation Start** – Initiates the complete pipeline, starting from data extraction through to model inference.

  * 🔗 *See Code: [`simulation_service.py → start_simulation()`](#code-description)*

* **Simulation End** – Terminates the running simulation.

  * 🔗 *See Code: [`simulation_service.py → stop_simulation()`](#code-description)*

#### 2. Status Indicators

* **Simulation Run** – Displays the current status of the pipeline (*Running* or *Stopped*).

  * 🔗 *See Code: [`simulation_service.py → get_simulation_status()`](#code-description)*

* **Data Window** – Shows the specific time range of data currently being analyzed.

  * 🔗 *See Code: [`episodes_service.py → get_current_window()`](#code-description)*

#### 3. Pod List Section

* Displays all pods being monitored in real time.
* Each pod is represented as a clickable button.
* The anomaly criticality level of each pod is indicated through a **color-coded scheme**:

  * **Red** – Critical anomaly

  * **Yellow** – Moderate anomaly

  * **Green** – Normal (no anomaly)

  * 🔗 *See Code: [`pods_service.py → get_all_pods()` and `pods_service.py → get_anomalous_pods()`](#code-description)*

---

## 3. Per Pod View Page

The **Per Pod View Page** provides a detailed breakdown of anomalies for an individual pod. It consists of the following sections:

### 3.1 Header Section

* **Pod Name** – Displays the selected pod’s identifier.
* **Normalized Toggle** – Allows switching between normalized values and raw values for all metrics.

  * 🔗 *See Code: [`pods_service.py → get_pod_raw_metrics()`](#code-description)*

### 3.2 Top Episodes Table

A summary table listing the most significant anomaly episodes for the pod.

* **Columns:**

  * **ID**, **Window**, **Duration**, **# Windows**, **Dominant**, **Peak z**, **Severity**, **Shape**

🔗 *See Code: [`episodes_service.py → get_top_episodes()`](#code-description)*

### 3.3 Per-Episode Section

#### Episode Header

* **Episode ID**, **Window**, **Window Selector**

  * 🔗 *See Code: [`episodes_service.py → get_episode_by_id()`](#code-description)*

#### Episode Details

* **Dominant Features**, **Peak z**, **Severity**, **Shape**

  * 🔗 *See Code: [`episodes_service.py → build_episode_details()`](#code-description)*

#### Top Contributors Table

* **Feature**, **Deviation vs Baseline**, **Peak z (raw)**, **t\_peak**, **Time Outside Band (s)**, **Contribution (%)**

  * 🔗 *See Code: [`pods_service.py → get_pod_feature_contribs()`](#code-description)*

#### Possible Causes

* Suggests potential root causes or hypotheses.

  * 🔗 \*See Code: *(Not implemented)*

### 3.4 Graphs Section

Visual representation of feature-level metrics for the pod.

* **Viewing Modes:**

  * **Episode View** – Graphs only for the episode duration.
  * **Overview** – Graphs for the entire runtime.

* **Highlights:**

  * Anomaly episodes shown as shaded red regions.
  * Episode boundaries marked with white separators.

🔗 \*See Code: 

## 4. Code Description

This section lists **important backend methods and API endpoints** with their **file locations**.

---

| API                                                                            | Description                                          | File Location                        |
| ------------------------------------------------------------------------------ | ---------------------------------------------------- | ------------------------------------ |
| `/simulation/start` → `start_simulation()`                                     | Starts data extraction + model inference pipeline.   | `app/services/simulation_service.py` |
| `/simulation/stop` → `stop_simulation()`                                       | Stops the running simulation.                        | `app/services/simulation_service.py` |
| `/simulation/status` → `get_simulation_status()`                               | Returns current pipeline status.                     | `app/services/simulation_service.py` |
| `/window/current` → `get_current_window()`                                     | Fetches current data window.                         | `app/services/episodes_service.py`   |
| `/pods/all` → `get_all_pods()` <br> `/pods/anomalous` → `get_anomalous_pods()` | Returns monitored pods + anomaly states.             | `app/services/pods_service.py`       |
| `/pods/{pod_id}/metrics` → `get_pod_raw_metrics()`                             | Toggles normalized/raw metric views.                 | `app/services/metrics_service.py`    |
| `/episodes/top` → `get_top_episodes()`                                         | Lists most significant anomaly episodes.             | `app/services/episodes_service.py`   |
| `/episodes/{episode_id}` → `get_episode_by_id()`                               | Fetches details for a specific episode.              | `app/services/episodes_service.py`   |
| `/episodes/{episode_id}/details` → `build_episode_details()`                   | Provides dominant features, peak z, severity, shape. | `app/services/episodes_service.py`   |
| `/pods/{pod_id}/contribs` → `get_pod_feature_contribs()`                       | Shows per-feature anomaly contribution.              | `app/services/pods_service.py`       |

---


## 4. How to Run the Application

Follow the steps below to set up and run the application locally:

### 1. Clone the Repository

```bash
git clone <your-repo-url>
cd Anomaly_Detector
```

---

### 2. Run the Backend

1. Navigate to the backend folder:

   ```bash
   cd Anomaly_Detector_backend
   ```

2. Set the `PYTHONPATH` to the current backend directory:

   **Windows (PowerShell / CMD):**

   ```bash
   set PYTHONPATH=%cd%
   ```

   **Linux / macOS (bash/zsh):**

   ```bash
   export PYTHONPATH=$(pwd)
   ```

3. Start the FastAPI backend with **uvicorn**:

   ```bash
   uvicorn --reload --app-dir AnomalyzerAPI app.main:app
   ```

4. Once running, open the **Swagger UI** for API testing:

   ```
   http://localhost:8000/docs
   ```

---

### 3. Run the Frontend

1. Navigate to the frontend folder:

   ```bash
   cd ../frontend
   ```

2. Start the development server:

   ```bash
   npm run dev
   ```

3. When prompted, press `o` (the letter **o**) to automatically open the UI in your default browser.

---

### 📘 Generating Doxygen Documentation for the Backend

To build and view the backend documentation, follow these steps:

1. **Install dependencies**

   * Install [Doxygen](https://www.doxygen.nl/download.html)
   * Install [Graphviz](https://graphviz.org/download/) (for generating diagrams)

2. **Navigate to the project root**

   ```bash
   cd Anomaly_Detector_backend
   ```

3. **Generate the documentation**
   Run the following command:

   ```bash
   doxygen Doxyfile
   ```

4. **View the documentation**
   Open the generated HTML index file in your browser:

   ```
   Anomaly_Detector_backend/docs/html/index.html
   ```

---



## 5. Glossary

* **Anomaly** – A deviation from expected system behavior.
* **Episode** – A time-bounded interval containing one or more anomalies.
* **Peak z-score** – Maximum statistical deviation from the baseline.
* **Pod** – A group of containers in Kubernetes.

---

