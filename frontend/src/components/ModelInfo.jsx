// src/components/Modellinfo.jsx
import React from 'react'
import { DataGrid } from '@mui/x-data-grid'
import Typography from '@mui/material/Typography'
import Box from '@mui/material/Box'

export default function ModelInfo({ info }) {
  const rows = Object.entries(info.coefficients || {}).map(([field, coef], id) => ({
    id, field, coef
  }))
  return (
    <Box mt={4}>
      <Typography variant="h6">Model Information</Typography>
      <Typography>Model: {info.model_name}</Typography>
      <Typography>Version: {info.version}</Typography>
      <Typography>Anomaly Threshold: {info.anomaly_threshold_percentile}</Typography>
      {rows.length ? (
        <div style={{ height: 300, marginTop: 16 }}>
          <DataGrid
            rows={rows}
            columns={[{ field: 'field' }, { field: 'coef', headerName: 'Coefficient', flex: 1 }]}
            pageSize={5}
          />
        </div>
      ) : (
        <Typography>No coefficient data available.</Typography>
      )}
    </Box>
  )
}
