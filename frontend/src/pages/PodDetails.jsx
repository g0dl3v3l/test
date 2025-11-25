// src/pages/PodDetails.jsx
import React, { useState, useEffect } from 'react'
import { useParams } from 'react-router-dom'
import { getPodFeatureContribs, getPodRawMetrics } from '../api'
import Container from '@mui/material/Container'
import Typography from '@mui/material/Typography'
import Box from '@mui/material/Box'
import Loader from '../components/Loader'
import { useTheme } from '@mui/material/styles'
import {
  PieChart,
  Pie,
  Cell,
  Tooltip as PieTooltip,
  Legend as PieLegend,
  ResponsiveContainer as ResponsivePieContainer,
  LineChart,
  Line,
  Scatter,
  ReferenceArea,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip as LineTooltip,
  ResponsiveContainer
} from 'recharts'

const COLORS = ['#0088FE', '#00C49F', '#FFBB28', '#FF8042', '#AA336A', '#6633AA']

export default function PodDetails() {
  const theme = useTheme()
  const { podId } = useParams()
  const [detail, setDetail] = useState(null)
  const [rawSeries, setRawSeries] = useState({ memory: [], cpu: [] })
  const [timeDomain, setTimeDomain] = useState({ min: 0, max: 0 })
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  // 1) load feature‑contribs + timestamps
  useEffect(() => {
    setLoading(true)
    getPodFeatureContribs(podId)
      .then(res => {
        setDetail(res.data)
        setError('')
      })
      .catch(err => {
        setError(err.response?.data?.detail || 'Failed to load pod data')
      })
      .finally(() => setLoading(false))
  }, [podId])

  // 2) once we have detail, fetch full raw history
  useEffect(() => {
    if (!detail) return

    getPodRawMetrics(
      podId,
      ['pod_memory_usage_bytes','pod_cpu_usage_cores_roll_std'],
      null,
      null
    )
      .then(res => {
        const pts = res.data.data.map(p => ({
          ts:    new Date(p.timestamp).getTime(),
          iso:   p.timestamp,
          mem:   p.values.pod_memory_usage_bytes,
          cpu:   p.values.pod_cpu_usage_cores_roll_std
        }))
        setRawSeries({
          memory: pts.map(p => ({ ts: p.ts, value: p.mem, iso: p.iso })),
          cpu:    pts.map(p => ({ ts: p.ts, value: p.cpu }))
        })
        setTimeDomain({
          min: new Date(res.data.start_ts).getTime(),
          max: new Date(res.data.end_ts).getTime()
        })
      })
      .catch(console.error)
  }, [detail, podId])

  if (loading) return <Loader />
  if (error) return (
    <Container sx={{ mt: 4 }}>
      <Typography color="error" variant="h6">{error}</Typography>
    </Container>
  )
  if (!detail) return (
    <Container sx={{ mt: 4 }}>
      <Typography>No data for pod "{podId}".</Typography>
    </Container>
  )

  // build pie data
  const pieData = Object.entries(detail.contributions || {})
    .filter(([, v]) => typeof v === 'number' && v !== 0 && !Number.isNaN(v))
    .map(([name, val]) => ({ name, value: Math.abs(val) }))

  // anomaly timestamps
  const anomalyTsSet = new Set(detail.anomaly_timestamps || [])
  const windowMs = 5 * 60 * 1000
  const fmtTime = ms => new Date(ms).toLocaleTimeString()

  return (
    <Container sx={{ mt: 4 }}>
      <Typography variant="h4" gutterBottom>
        Pod: {detail.pod_id}
      </Typography>
      <Typography variant="subtitle1" gutterBottom>
        Total Anomalies: {detail.anomaly_count}
      </Typography>

      {/* Pie Chart */}
      {pieData.length > 0 && (
        <Box sx={{ width: '100%', height: 350, mt: 3 }}>
          <ResponsivePieContainer>
            <PieChart>
              <Pie
                data={pieData}
                dataKey="value"
                nameKey="name"
                cx="50%"
                cy="50%"
                outerRadius="80%"
                label={({ name, percent }) => `${name}: ${(percent * 100).toFixed(0)}%`}
                paddingAngle={3}
              >
                {pieData.map((_, i) => (
                  <Cell key={i} fill={COLORS[i % COLORS.length]} />
                ))}
              </Pie>
              <PieTooltip formatter={v => v.toFixed(2)} />
              <PieLegend layout="horizontal" verticalAlign="bottom" align="center" />
            </PieChart>
          </ResponsivePieContainer>
        </Box>
      )}

      {/* Memory Usage */}
      {/* Memory Usage */}
<Box sx={{ width: '100%', height: 300, mt: 4 }}>
  <Typography variant="h6" gutterBottom>
    Memory Usage (bytes)
  </Typography>
  <ResponsiveContainer>
    <LineChart data={rawSeries.memory}>
      <CartesianGrid strokeDasharray="3 3" />
      <XAxis
        dataKey="ts"
        type="number"
        domain={[timeDomain.min, timeDomain.max]}
        tickFormatter={fmtTime}
      />
      <YAxis />

      {/* shade every anomaly window */}
      {detail.anomaly_timestamps.map(aTs => {
        const aMs = new Date(aTs).getTime()
        return (
          <ReferenceArea
            key={aTs}
            x1={aMs - windowMs}
            x2={aMs}
            strokeOpacity={0}
            fill={theme.palette.error.light}
            fillOpacity={0.2}
          />
        )
      })}

      <Line
        type="monotone"
        dataKey="value"
        dot={false}
        stroke={theme.palette.primary.main}
      />

      {/* optional red dot at the exact anomaly timestamp */}
      <Scatter
        data={rawSeries.memory.filter(pt =>
          detail.anomaly_timestamps.includes(pt.iso)
        )}
        dataKey="value"
        fill={theme.palette.error.main}
      />

      <LineTooltip labelFormatter={ms => new Date(ms).toLocaleString()} />
    </LineChart>
  </ResponsiveContainer>
</Box>

      {/* CPU Variability */}
      <Box sx={{ width: '100%', height: 300, mt: 4, mb: 4 }}>
        <Typography variant="h6" gutterBottom>
          CPU Usage Variability (5 min roll‑std)
        </Typography>
        <ResponsiveContainer>
          <LineChart data={rawSeries.cpu}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis
              dataKey="ts"
              type="number"
              domain={[timeDomain.min, timeDomain.max]}
              tickFormatter={fmtTime}
            />
            <YAxis />
            {detail.anomaly_timestamps.map(aTs => {
              const aMs = new Date(aTs).getTime()
              return (
                <ReferenceArea
                  key={aTs}
                  x1={aMs - windowMs}
                  x2={aMs}
                  strokeOpacity={0}
                  fill={theme.palette.error.light}
                  fillOpacity={0.2}
                />
              )
            })}
            <Line
              type="monotone"
              dataKey="value"
              dot={false}
              stroke={theme.palette.secondary.main}
            />
            <LineTooltip labelFormatter={ms => new Date(ms).toLocaleString()} />
          </LineChart>
        </ResponsiveContainer>
      </Box>
    </Container>
  )
}
