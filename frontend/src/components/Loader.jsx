// src/components/loader.jsx
import React from 'react'
import Box from '@mui/material/Box'
import CircularProgress from '@mui/material/CircularProgress'

export default function Loader() {
  return (
    <Box display="flex" justifyContent="center" alignItems="center" mt={2}>
      <CircularProgress />
    </Box>
  )
}
