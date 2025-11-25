// src/components/podList.jsx
import React, { useEffect, useState, useCallback } from 'react'
import { useNavigate } from 'react-router-dom'
import Box from '@mui/material/Box'
import Stack from '@mui/material/Stack'
import Button from '@mui/material/Button'
import Typography from '@mui/material/Typography'
import StorageIcon from '@mui/icons-material/Storage'
import { getAllPods, getPodDlSummary } from '../api'

// Map severity levels to MUI Button colors
const SEVERITY_COLOR = {
  None:     'success',
  Low:      'info',
  Medium:   'warning',
  High:     'error',
  Critical: 'error',
}

export default function Dashboard() {
  const [summaries, setSummaries] = useState([])
  const navigate = useNavigate()

  // Fetch pods + DL summaries (with severity)
  const fetchSummaries = useCallback(async () => {
    try {
      const { data: pods } = await getAllPods()
      const results = await Promise.all(
        pods.map(p => getPodDlSummary(p.pod_id).then(r => r.data))
      )
      setSummaries(results)
    } catch (err) {
      console.error('Failed to load pod summaries:', err)
    }
  }, [])

  // Initial fetch + poll every second
  useEffect(() => {
    fetchSummaries()
    const interval = setInterval(fetchSummaries, 1000)
    return () => clearInterval(interval)
  }, [fetchSummaries])

  const handleClick = (podId, startTs) => {
    if (!startTs) {
      return navigate('/anomalies')
    }
    navigate(
      `/anomalies/${encodeURIComponent(podId)}/${encodeURIComponent(startTs)}`
    )
  }

  return (
    <>
      <Box display="flex" alignItems="center" mb={2}>
        <StorageIcon sx={{ mr: 1 }} />
        <Typography variant="h6">Pods List</Typography>
      </Box>
      <Stack spacing={1} sx={{ mt: 1 }}>
        {summaries.length ? (
          summaries.map(({ pod_id, severity, anomaly_windows }) => {
            const color = SEVERITY_COLOR[severity] || 'default'
            const startTs = anomaly_windows?.[0]?.start ?? ''
            return (
              <Button
                key={pod_id}
                variant="outlined"
                color={color}
                onClick={() => handleClick(pod_id, startTs)}
              >
                {pod_id} ({severity})
              </Button>
            )
          })
        ) : (
          <Typography>No pods tracked yet.</Typography>
        )}
      </Stack>
    </>
  )
}
