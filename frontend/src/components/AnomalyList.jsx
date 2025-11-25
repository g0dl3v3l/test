// src/components/AnomalyList.jsx
import React, { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Container,
  Typography,
  Table,
  TableHead,
  TableBody,
  TableRow,
  TableCell,
  Button
} from '@mui/material'
import { getAllPods, getPodDlSummary } from '../api'

// map severity to emoji
const EMOJI = {
  None:     '✅',
  Low:      '🟢',
  Medium:   '🟡',
  High:     '🔴',
  Critical: '💥',
}

export default function AnomalyList() {
  const [rows, setRows] = useState([])
  const navigate = useNavigate()

  useEffect(() => {
    (async () => {
      // 1) list all pods
      const { data: pods } = await getAllPods()
      // 2) fetch each DL summary
      const summaries = await Promise.all(
        pods.map(p => getPodDlSummary(p.pod_id).then(r => r.data))
      )
      setRows(summaries)
    })()
  }, [])

  return (
    <Container sx={{ mt: 4 }}>
      <Typography variant="h5" gutterBottom>
        Anomaly Summaries
      </Typography>
      <Table>
        <TableHead>
          <TableRow>
            <TableCell>Pod ID</TableCell>
            <TableCell>Severity</TableCell>
            <TableCell>Feature Contribution</TableCell>
            <TableCell>View</TableCell>
          </TableRow>
        </TableHead>
        <TableBody>
          {rows.map(r => (
            <TableRow key={r.pod_id}>
              <TableCell>{r.pod_id}</TableCell>

              {/* Severity with emoji */}
              <TableCell>
                {EMOJI[r.severity] ?? ''}&nbsp;{r.severity}
              </TableCell>

              {/* Feature contributions */}
              <TableCell>
                {Object.entries(r.feature_errors)
                  .sort(([,a], [,b]) => b - a)
                  .map(([feat, err]) => `${feat}: ${err.toFixed(3)}`)
                  .join(', ')}
              </TableCell>

              {/* View button */}
              <TableCell>
                <Button
                  variant="outlined"
                  size="small"
                  onClick={() =>
                    navigate(
                      `/anomalies/${encodeURIComponent(
                        r.pod_id
                      )}/${encodeURIComponent(
                        r.anomaly_windows[0]?.start
                      )}`
                    )
                  }
                >
                  View
                </Button>
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </Container>
  )
}
