// src/mocks/anomalies.js
export const dummyAnomalies = [
  {
    id: 1,                       // DataGrid needs a unique `id` field
    pod_id: "mypod-123",
    timestamp: "2025-07-25T13:12:00Z",
    anomaly_score: 0.92,
    features: [
      { name: "CPU_Usage", contribution: 34, value: 92.5 },
      { name: "Pod_Restarts", contribution: 28, value: 5 },
      { name: "Memory_Usage", contribution: 20, value: 78.3 }
    ]
  },
  {
    id: 2,
    pod_id: "pod-xyz",
    timestamp: "2025-07-25T13:10:00Z",
    anomaly_score: 0.76,
    features: [
      { name: "Node_Latency", contribution: 44, value: 120 },
      { name: "Disk_IO", contribution: 30, value: 300 }
    ]
  }
]

export const dummyAnomalyDetails = {
  pod_id: "mypod-123",
  timestamp: "2025-07-25T13:12:00Z",
  anomaly_score: 0.92,
  features: [
    { name: "CPU_Usage", contribution: 34, value: 92.5 },
    { name: "Pod_Restarts", contribution: 28, value: 5 },
    { name: "Memory_Usage", contribution: 20, value: 78.3 }
  ]
}
