// src/components/SimulationControl.jsx
import React, { useEffect, useState, useCallback } from 'react'
import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import {
  startSimulation,
  stopSimulation,
  getSimulationStatus,
} from '../api'

export default function SimulationControl({ onStatusChange }) {
  const [running, setRunning] = useState(false)
  const [dataWindow, setDataWindow] = useState({ start: null, end: null })

  // poll simulation status & data-window
  const poll = useCallback(async () => {
    try {
      const { data } = await getSimulationStatus()
      setRunning(data.running)
      setDataWindow({
        start: data.data_start,
        end:   data.data_end,
      })
      onStatusChange(data.running)
    } catch (err) {
      console.error('Status poll failed', err)
    }
  }, [onStatusChange])

  useEffect(() => {
    poll()
    const id = setInterval(poll, 2000)
    return () => clearInterval(id)
  }, [poll])

  const handleStart = async () => {
    try {
      await startSimulation()
      await poll()
    } catch (err) {
      console.error('Start failed', err)
    }
  }

  const handleStop = async () => {
    try {
      await stopSimulation()
      await poll()
    } catch (err) {
      console.error('Stop failed', err)
    }
  }

  return (
    <Stack direction="row" spacing={2} alignItems="center" mb={2}>
      <Button variant="contained" onClick={handleStart}>
        ▶ Start Simulation
      </Button>
      <Button variant="outlined" color="error" onClick={handleStop}>
        ■ Stop Simulation
      </Button>
      <Typography>
        Simulation running: {running ? 'Yes' : 'No'}
      </Typography>
      {dataWindow.start && dataWindow.end && (
        <Typography variant="body2" sx={{ ml: 2 }}>
          Data window: {new Date(dataWindow.start).toLocaleString()} – 
          {new Date(dataWindow.end).toLocaleString()}
        </Typography>
      )}
    </Stack>
  )
}
