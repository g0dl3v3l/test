import axios from 'axios'

const API_BASE = import.meta.env.VITE_API_BASE || 'https://anomaly-test.accionbreeze.com'

export const startSimulation = () =>
  axios.post(`${API_BASE}/simulation/start`, {
    bucket: 'your-bucket',
    prefix: 'metrics/',
    last_hours: 1,
  })

export const stopSimulation = () =>
  axios.post(`${API_BASE}/simulation/stop`)

export const getSimulationStatus = () =>
  axios.get(`${API_BASE}/simulation/status`)

export const getAllPods = () =>
  axios.get(`${API_BASE}/pods/all`)

export const getModelInfo = () =>
  axios.get(`${API_BASE}/model/info`)

export const getPodFeatureContribs = (podId) =>
  axios.get(`${API_BASE}/pods/${podId}/feature_contribs`)

// existing DL summary (kept as-is for your other views)
export const getPodDlSummary = (podId) =>
  axios.get(`${API_BASE}/pods/${podId}/dl_summary`)

// -------- NEW: episodes list + episode detail --------

// List merged episodes for a pod
export const getPodEpisodes = (podId, { maxGapSec = 0, topK = 5 } = {}) =>
  axios.get(`${API_BASE}/pods/${podId}/episodes`, {
    params: { max_gap_sec: maxGapSec, top_k: topK },
  })

// Get a single episode’s detail (series + diagnostics)
// `features` should be the exact array your backend expects.
// `normalized=true` shows z-values for level features; pct_change stays raw.
export const getEpisodeDetail = (podId, episodeId, features, { normalized = true } = {}) =>
  axios.get(`${API_BASE}/pods/${podId}/episode/${episodeId}/detail`, {
    params: {
      features: features.join(','),
      normalized,
    },
  })

/**
 * (unchanged) raw metrics helper used by other pages
 */
export function getPodRawMetrics(podId, features, startTs = null, endTs = null) {
  const params = { features: features.join(',') }
  if (startTs) params.start_ts = startTs
  if (endTs)   params.end_ts   = endTs
  return axios.get(`${API_BASE}/pods/${podId}/raw_metrics`, { params })
}

// existing
export const getAnomalies = () =>
  axios.get(`${API_BASE}/anomalies`)
export const getAnomaly = (podId, timestamp) =>
  axios.get(`${API_BASE}/anomalies/${podId}/${encodeURIComponent(timestamp)}`)
