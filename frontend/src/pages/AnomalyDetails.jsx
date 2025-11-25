// src/pages/AnomalyDetails.jsx
import React, { useEffect, useMemo, useState, useCallback, useRef } from 'react'
import { useParams } from 'react-router-dom'
import {
  Container,
  Typography,
  Box,
  Table,
  TableHead,
  TableBody,
  TableRow,
  TableCell,
  FormGroup,
  FormControlLabel,
  Checkbox,
  Switch,
  Select,
  MenuItem,
  Stack,
  TextField,
  Tooltip as MuiTooltip,
  Paper,
  ToggleButton,
  ToggleButtonGroup,
} from '@mui/material'
import Loader from '../components/Loader'
import { getPodEpisodes, getEpisodeDetail, getPodRawMetrics } from '../api'
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  ReferenceArea,
  ReferenceLine,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from 'recharts'

// Canonical features (order -> chart order)
const FEATURE_LIST = [
  'pod_memory_usage_bytes',
  'pod_cpu_usage_cores_pct_change',
  'pod_network_receive_bytes_per_sec_pct_change',
  'pod_network_transmit_bytes_per_sec_pct_change',
]

// (kept, but not used for stroke anymore to unify color)
const COLORS = {
  pod_memory_usage_bytes: '#8884d8',
  pod_cpu_usage_cores_pct_change: '#82ca9d',
  pod_network_receive_bytes_per_sec_pct_change: '#ffc658',
  pod_network_transmit_bytes_per_sec_pct_change: '#ff7300',
}

// Unified line color + thicker stroke for all charts
const UNIFIED_LINE_COLOR = '#1976d2'
const UNIFIED_LINE_STROKE = 2.8

const FEAT_LABEL = {
  pod_cpu_usage_cores_pct_change: 'CPU Usage (%Δ)',
  pod_memory_usage_bytes: 'Memory Usage (bytes)',
  pod_network_receive_bytes_per_sec_pct_change: 'Net RX (%Δ)',
  pod_network_transmit_bytes_per_sec_pct_change: 'Net TX (%Δ)',
}

function isPctChange(feat) {
  return feat.endsWith('_pct_change')
}
function formatBytes(bytes) {
  if (bytes == null || Number.isNaN(bytes)) return '—'
  const b = Number(bytes)
  if (Math.abs(b) >= 1e9) return (b / 1e9).toFixed(2) + ' GB'
  if (Math.abs(b) >= 1e6) return (b / 1e6).toFixed(2) + ' MB'
  if (Math.abs(b) >= 1e3) return (b / 1e3).toFixed(2) + ' KB'
  return b.toFixed(0) + ' B'
}
function fmtRawForFeature(feat, v) {
  if (v == null || Number.isNaN(v)) return '—'
  if (isPctChange(feat)) return `${(Number(v) * 100).toFixed(2)}%`
  if (feat === 'pod_memory_usage_bytes') return formatBytes(v)
  return Number(v).toFixed(3)
}
function fmtTime(s) {
  try {
    return new Date(s).toLocaleTimeString()
  } catch { return s }
}
function fmtDuration(sec) {
  if (sec == null) return ''
  const s = Math.max(0, Math.floor(sec))
  const h = Math.floor(s / 3600)
  const m = Math.floor((s % 3600) / 60)
  const r = s % 60
  const parts = []
  if (h) parts.push(`${h}h`)
  if (m) parts.push(`${m}m`)
  if (r || parts.length === 0) parts.push(`${r}s`)
  return parts.join(' ')
}

function deviationLabel(dir) {
  if (dir === 'up') return 'Above band (↑)'
  if (dir === 'down') return 'Below band (↓)'
  return 'Within band (↔)'
}

// Simple “possible causes” text by detected shape
function shapeCauses(shape) {
  const map = {
    spike: {
      meaning: 'Short, sharp excursion.',
      causes: 'Traffic burst, hot endpoint, brief dependency hiccup.',
      checks: 'Ingress RPS, errors/latency at onset, autoscaler events, GC/throttling.',
      action: 'If transient, monitor; if repeating, rate-limit or bump burst capacity.',
    },
    step: {
      meaning: 'Level jumps and stays.',
      causes: 'Config/deploy change, limits/requests tweak, feature flag, topology shift.',
      checks: 'Recent deploys/config diffs, container limits, OOM/restart patterns.',
      action: 'Treat as regression until proven otherwise; rollback or fix config.',
    },
    drift: {
      meaning: 'Monotonic rise/fall.',
      causes: 'Load trend, memory leak/cache growth, retry buildup, background job.',
      checks: 'Trend vs thresholds, queue depth/retries, heap usage growth rate.',
      action: 'Capacity plan / tune backoff, add limits before breaching SLOs.',
    },
    variance_surge: {
      meaning: 'Volatility jumps (mean ~same).',
      causes: 'Noisy workload, HPA oscillations, throttling flap, intermittent dependency.',
      checks: 'Scale events, CPU throttling, request variance, upstream jitter.',
      action: 'Add smoothing/hysteresis, stabilize autoscaler, tune backoff jitter.',
    },
    oscillation: {
      meaning: 'Frequent up/down cycles.',
      causes: 'Feedback loop, retry/backoff clash, cron/periodic jobs, probe timing.',
      checks: 'Period vs cron/HPA windows, retry policy, probe intervals.',
      action: 'De-sync periods, add hysteresis, adjust backoff.',
    },
    burst_train: {
      meaning: 'Many spikes packed together.',
      causes: 'Batched traffic, cache stampede, retry storms, queue flushes.',
      checks: 'Queue metrics, cache hit/miss, error bursts, downstream saturation.',
      action: 'Rate limit/batch sizing, caching/coalescing, autoscaling burst buffer.',
    },
    flatline: {
      meaning: 'Near-zero or constant signal.',
      causes: 'Exporter/scrape failure, pod stalled, network partition.',
      checks: 'Pod restarts, node pressure, scrape errors, health probes.',
      action: 'Fix telemetry/workload health; treat as reliability issue.',
    },
    null: null,
    undefined: null,
  }
  return map[shape ?? 'null']
}

export default function AnomalyDetails() {
  const { podId } = useParams()

  // server params (user-tunable)
  const [mergeGapSec, setMergeGapSec] = useState(0)     // default 0 (no merge)
  const [topK, setTopK] = useState(10)

  // UI options
  const [normalized, setNormalized] = useState(true)
  const [selectedFeatures, setSelectedFeatures] = useState(FEATURE_LIST)

  // data
  const [episodes, setEpisodes] = useState([])
  const [episodeId, setEpisodeId] = useState(null)
  const [detail, setDetail] = useState(null)

  // episode series
  const [series, setSeries] = useState([])
  const [timeDomain, setTimeDomain] = useState({ min: 0, max: 0 })

  // overview series (full range across episodes)
  const [overviewSeries, setOverviewSeries] = useState([])
  const [overviewDomain, setOverviewDomain] = useState({ min: 0, max: 0 })

  // charts view mode: 'episode' | 'overview'
  const [viewMode, setViewMode] = useState('episode')

  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  // avoid piling requests
  const inflight = useRef(false)

  // --- FETCHERS ----------------------------------------------------

  // RETURN the episodes list so callers can pass it to overview fetch
  const fetchEpisodes = useCallback(async () => {
    if (inflight.current) return []
    inflight.current = true
    try {
      const { data } = await getPodEpisodes(podId, { maxGapSec: mergeGapSec, topK })
      const eps = data?.episodes || []
      setEpisodes(eps)

      // keep/repair selection
      if (!eps.length) {
        setEpisodeId(null)
      } else if (!episodeId || !eps.some(e => e.id === episodeId)) {
        setEpisodeId(eps[0].id)
      }
      setError('')
      return eps
    } catch (err) {
      setError(err?.response?.data?.detail || 'Failed to load episodes')
      return []
    } finally {
      inflight.current = false
    }
  }, [podId, mergeGapSec, topK, episodeId])

  const fetchEpisodeDetail = useCallback(async () => {
    if (!episodeId || inflight.current) return
    inflight.current = true
    try {
      const { data } = await getEpisodeDetail(podId, episodeId, FEATURE_LIST, { normalized })
      setDetail(data)

      const pts = (data.series || []).map(p => ({
        ts: new Date(p.timestamp).getTime(),
        ...p.values,
      }))
      setSeries(pts)
      if (pts.length) {
        const ts = pts.map(p => p.ts)
        setTimeDomain({ min: Math.min(...ts), max: Math.max(...ts) })
      }
      setError('')
    } catch (err) {
      setError(err?.response?.data?.detail || 'Failed to load episode detail')
    } finally {
      inflight.current = false
    }
  }, [podId, episodeId, normalized])

  // Overview = raw/normalized metrics across min(start) .. max(end) of known episodes
  const fetchOverviewSeries = useCallback(async (epsList) => {
    const eps = epsList || episodes
    if (!eps || eps.length === 0) {
      setOverviewSeries([])
      return
    }
    const minStart = Math.min(...eps.map(e => new Date(e.start).getTime()))
    const maxEnd   = Math.max(...eps.map(e => new Date(e.end).getTime()))
    try {
      // pass normalized flag; extra arg is safely ignored if wrapper doesn’t use it
      const { data } = await getPodRawMetrics(
        podId,
        FEATURE_LIST,
        new Date(minStart).toISOString(),
        new Date(maxEnd).toISOString(),
        { normalized }
      )
      const raw = data?.data || data?.series || []
      const pts = raw.map(p => ({
        ts: new Date(p.timestamp).getTime(),
        ...p.values,
      }))
      setOverviewSeries(pts)
      if (pts.length) {
        const ts = pts.map(p => p.ts)
        setOverviewDomain({ min: Math.min(...ts), max: Math.max(...ts) })
      } else {
        setOverviewDomain({ min: minStart, max: maxEnd })
      }
    } catch (err) {
      console.warn('Overview fetch failed', err?.response?.data || err?.message)
      setOverviewSeries([])
    }
  }, [episodes, podId, normalized])

  // --- LIFECYCLE ---------------------------------------------------

  // initial load (episodes -> detail -> overview(eps))
  useEffect(() => {
    let mounted = true
    ;(async () => {
      setLoading(true)
      const eps = await fetchEpisodes()
      await fetchEpisodeDetail()
      await fetchOverviewSeries(eps)
      if (mounted) setLoading(false)
    })()
    return () => { mounted = false }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [podId])

  // when params change, refetch list first, then detail and overview (pass fresh eps)
  useEffect(() => {
    (async () => {
      const eps = await fetchEpisodes()
      await fetchEpisodeDetail()
      await fetchOverviewSeries(eps)
    })()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mergeGapSec, topK])

  // when episode or normalized changes, refetch detail (overview uses normalized too for consistency)
  useEffect(() => {
    fetchEpisodeDetail()
    fetchOverviewSeries()
  }, [episodeId, normalized, fetchEpisodeDetail, fetchOverviewSeries])

  // SAFER polling (every 20s, skip if a request is in flight). Also pass eps -> overview.
  useEffect(() => {
    const id = setInterval(async () => {
      if (!inflight.current) {
        const eps = await fetchEpisodes()
        await Promise.all([fetchEpisodeDetail(), fetchOverviewSeries(eps)])
      }
    }, 20000)
    return () => clearInterval(id)
  }, [fetchEpisodes, fetchEpisodeDetail, fetchOverviewSeries])

  const selectedEpisode = useMemo(
    () => episodes.find(e => e.id === episodeId) || null,
    [episodes, episodeId]
  )

  const handleFeatureToggle = feat => {
    setSelectedFeatures(sf =>
      sf.includes(feat) ? sf.filter(x => x !== feat) : [...sf, feat]
    )
  }

  if (loading) return <Loader />
  if (error)
    return (
      <Container sx={{ mt: 4 }}>
        <Typography color="error" variant="h6">
          {error}
        </Typography>
      </Container>
    )
  if (!episodes.length || !selectedEpisode || !detail)
    return (
      <Container sx={{ mt: 4 }}>
        <Stack direction="row" alignItems="center" spacing={2} mb={2}>
          <Typography variant="h4" sx={{ flex: 1 }}>
            Pod: {podId}
          </Typography>
        </Stack>
        <Typography>No episodes for pod “{podId}”. Try increasing Top-K or Merge Gap.</Typography>
      </Container>
    )

  const baseline = selectedEpisode.baseline || detail.episode?.baseline || null
  const showBandsFor =
    viewMode === 'episode' && normalized && baseline?.feature && !isPctChange(baseline.feature)
      ? baseline.feature
      : null

  const chartData = viewMode === 'overview' ? overviewSeries : series
  const domain = viewMode === 'overview' ? overviewDomain : timeDomain

  return (
    <Container sx={{ mt: 4 }}>
      {/* Header + Controls */}
      <Stack direction="row" alignItems="center" spacing={2} mb={2}>
        <Typography variant="h4" sx={{ flex: 1 }}>
          Pod: {podId}
        </Typography>
        <FormControlLabel
          control={<Switch checked={normalized} onChange={() => setNormalized(v => !v)} />}
          label="Normalized"
        />
      </Stack>

      {/* Episodes Table */}
      <Paper variant="outlined" sx={{ mb: 3 }}>
        <Box p={2}>
          <Typography variant="h6" gutterBottom>Top Episodes</Typography>
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>ID</TableCell>
                <TableCell>Window</TableCell>
                <TableCell align="right">Duration</TableCell>
                <TableCell align="right"># Windows</TableCell>
                <TableCell>Dominant</TableCell>
                <TableCell align="right">Peak z</TableCell>
                <TableCell align="right">Severity</TableCell>
                <TableCell>Shape</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {episodes.map(e => (
                <TableRow
                  key={e.id}
                  hover
                  selected={e.id === episodeId}
                  onClick={() => setEpisodeId(e.id)}
                  sx={{ cursor: 'pointer' }}
                >
                  <TableCell>#{e.id}</TableCell>
                  <TableCell>
                    {fmtTime(e.start)} – {fmtTime(e.end)}
                  </TableCell>
                  <TableCell align="right">{fmtDuration(e.duration_sec)}</TableCell>
                  <TableCell align="right">{e.n_windows}</TableCell>
                  <TableCell>{e.dominant_feature}</TableCell>
                  <TableCell align="right">{(e.peak_z ?? '').toString()}</TableCell>
                  <TableCell align="right">{(e.severity ?? '').toString()}</TableCell>
                  <TableCell>
                    {e.shape ? (
                      <MuiTooltip title={`confidence ${(e.shape_confidence ?? 0)}`}>
                        <span>{e.shape}</span>
                      </MuiTooltip>
                    ) : '—'}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </Box>
      </Paper>

      {/* Episode selector */}
      <Stack direction="row" alignItems="center" spacing={2} mb={1}>
        <Typography variant="h6" sx={{ flex: 1 }}>
          Episode #{selectedEpisode.id}: {fmtTime(selectedEpisode.start)} – {fmtTime(selectedEpisode.end)}
        </Typography>
        <Select size="small" value={episodeId} onChange={e => setEpisodeId(e.target.value)}>
          {episodes.map(e => (
            <MenuItem key={e.id} value={e.id}>
              {`#${e.id} • ${fmtTime(e.start)}–${fmtTime(e.end)} • ${e.dominant_feature}`}
            </MenuItem>
          ))}
        </Select>
      </Stack>

      {/* Dominant summary line (kept) */}
      <Typography variant="body1" gutterBottom>
        <strong>Dominant:</strong> {selectedEpisode.dominant_feature} ({selectedEpisode.direction}) &nbsp;•&nbsp;
        <strong>Peak z:</strong> {selectedEpisode.peak_z} &nbsp;•&nbsp;
        <strong>Severity:</strong> {selectedEpisode.severity} &nbsp;•&nbsp;
        <strong>Shape:</strong> {selectedEpisode.shape || '—'} {selectedEpisode.shape && `(conf: ${selectedEpisode.shape_confidence})`}
      </Typography>

      {/* Diagnostics (Top Contributors) */}
      {(detail.diagnostics?.length || 0) > 0 && (
        <Box mb={2}>
          <Typography variant="h6">Diagnostics (Top Contributors)</Typography>
          <Table size="small" sx={{ mt: 1 }}>
            <TableHead>
              <TableRow>
                <TableCell>Feature</TableCell>
                <TableCell>Deviation vs Baseline</TableCell>
                <TableCell align="right">Peak z (raw)</TableCell>
                <TableCell>t_peak</TableCell>
                <TableCell align="right">Time Outside Band (s)</TableCell>
                <TableCell align="right">Contribution (%)</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {detail.diagnostics.map((d, i) => (
                <TableRow key={i}>
                  <TableCell>{FEAT_LABEL[d.feature] || d.feature}</TableCell>
                  <TableCell>{deviationLabel(d.direction)}</TableCell>
                  <TableCell align="right">
                    {d.peak_z} {`(raw: ${fmtRawForFeature(d.feature, d.peak_raw)})`}
                  </TableCell>
                  <TableCell>{d.t_peak}</TableCell>
                  <TableCell align="right">{d.time_outside_band_sec}</TableCell>
                  <TableCell align="right">{d.contribution_pct}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </Box>
      )}

      {/* Possible causes */}
      {selectedEpisode?.shape && shapeCauses(selectedEpisode.shape) && (
        <Paper variant="outlined" sx={{ p: 2, mb: 3 }}>
          <Typography variant="h6" gutterBottom>Possible causes</Typography>
          <Typography variant="body2" gutterBottom>
            <strong>Shape:</strong> {selectedEpisode.shape}
          </Typography>
          <Typography variant="body2"><strong>Meaning:</strong> {shapeCauses(selectedEpisode.shape).meaning}</Typography>
          <Typography variant="body2"><strong>Typical causes:</strong> {shapeCauses(selectedEpisode.shape).causes}</Typography>
          <Typography variant="body2"><strong>What to check:</strong> {shapeCauses(selectedEpisode.shape).checks}</Typography>
          <Typography variant="body2"><strong>Action bias:</strong> {shapeCauses(selectedEpisode.shape).action}</Typography>
        </Paper>
      )}

      {/* Feature charts */}
      <Box mb={2}>
        <Stack direction="row" justifyContent="space-between" alignItems="center" mb={1}>
          <Typography variant="h6">Series</Typography>
          <ToggleButtonGroup
            size="small"
            exclusive
            value={viewMode}
            onChange={(_, v) => v && setViewMode(v)}
          >
            <ToggleButton value="episode">Episode view</ToggleButton>
            <ToggleButton value="overview">Overview</ToggleButton>
          </ToggleButtonGroup>
        </Stack>

        <Box sx={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: 2 }}>
          {FEATURE_LIST
            .filter(f => selectedFeatures.includes(f))
            .map(feat => {
              const isLevel = !isPctChange(feat)
              return (
                <Box key={feat} sx={{ width: '100%', height: 320 }}>
                  <Typography variant="subtitle2" gutterBottom>
                    {FEAT_LABEL[feat]}
                  </Typography>
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={chartData}>
                      <CartesianGrid strokeDasharray="3 3" />
                      <XAxis
                        dataKey="ts"
                        type="number"
                        domain={[domain.min, domain.max]}
                        tickFormatter={ms => new Date(ms).toLocaleString()}
                      />
                      <YAxis
                        width={80}
                        tickFormatter={
                          isLevel && feat === 'pod_memory_usage_bytes' && !normalized
                            ? formatBytes
                            : undefined
                        }
                      />

                      {/* Shade: episode view -> the selected episode window; overview -> all episodes */}
                      {viewMode === 'episode' ? (
                        <ReferenceArea
                          x1={new Date(selectedEpisode.start).getTime()}
                          x2={new Date(selectedEpisode.end).getTime()}
                          strokeOpacity={0}
                          fillOpacity={0.12}          // darker than before
                          fill="#e53935"
                        />
                      ) : (
                        episodes.map((e) => (
                          <ReferenceArea
                            key={e.id}
                            x1={new Date(e.start).getTime()}
                            x2={new Date(e.end).getTime()}
                            strokeOpacity={0}
                            fillOpacity={0.22}        // darker overview shading
                            fill="#e53935"
                          />
                        ))
                      )}

                      {/* Baseline band lines (episode+normalized+non-% and matching feature) */}
                      {showBandsFor === feat && (
                        <>
                          <ReferenceLine y={baseline.p95_z} stroke="#999" strokeDasharray="4 4" />
                          <ReferenceLine y={baseline.p5_z} stroke="#999" strokeDasharray="4 4" />
                        </>
                      )}

                      <Line
                        type="monotone"
                        dataKey={feat}
                        stroke={UNIFIED_LINE_COLOR}
                        strokeWidth={UNIFIED_LINE_STROKE}
                        dot={false}
                        isAnimationActive={false}
                      />
                      <Legend verticalAlign="top" height={24} />
                      <Tooltip
                        labelFormatter={ms => new Date(ms).toLocaleString()}
                        formatter={(value, name) => {
                          // When normalized => show z (plain number)
                          if (normalized) {
                            return [Number(value).toFixed(3), FEAT_LABEL[name] || name]
                          }
                          // Raw view: format %Δ and bytes nicely
                          if (isPctChange(name)) {
                            return [`${(Number(value) * 100).toFixed(2)}%`, FEAT_LABEL[name] || name]
                          }
                          if (name === 'pod_memory_usage_bytes') {
                            return [formatBytes(value), FEAT_LABEL[name] || name]
                          }
                          return [Number(value).toFixed(3), FEAT_LABEL[name] || name]
                        }}
                      />
                    </LineChart>
                  </ResponsiveContainer>
                </Box>
              )
            })}
        </Box>
      </Box>

      {/* Feature toggles */}
      <Box mb={2}>
        <FormGroup row>
          {FEATURE_LIST.map(feat => (
            <FormControlLabel
              key={feat}
              control={
                <Checkbox
                  checked={selectedFeatures.includes(feat)}
                  onChange={() => handleFeatureToggle(feat)}
                />
              }
              label={FEAT_LABEL[feat]}
            />
          ))}
        </FormGroup>
      </Box>
    </Container>
  )
}
