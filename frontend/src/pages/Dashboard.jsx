// src/pages/Dashboard.jsx
import React from 'react'
import { getAllPods, getModelInfo } from '../api'
import SimulationControl from '../components/SimulationControl'
import PodList from '../components/PodList'
import ModelInfo from '../components/ModelInfo'

export default function Dashboard() {
  const [pods, setPods] = React.useState([])
  const [info, setInfo] = React.useState({ coefficients: {} })

  // Fetch both pods and model info
  const fetchData = async () => {
    try {
      const [podsRes, infoRes] = await Promise.all([
        getAllPods(),
        getModelInfo()
      ])
      setPods(podsRes.data)
      setInfo(infoRes.data)
    } catch (err) {
      console.error('Failed to fetch dashboard data', err)
    }
  }

  React.useEffect(() => {
    fetchData()
    const id = setInterval(fetchData, 2000)
    return () => clearInterval(id)
  }, [])

  return (
    <>
      {/* Pass fetchData down so SimulationControl can trigger a pods refresh */}
      <SimulationControl
        onStatusChange={(running) => {}}
        onRefreshPods={fetchData}
      />

      {/* Now the PodList heading lives in SimulationControl;
          here we just render the list itself */}
      <PodList
        pods={pods}
        threshold={info.anomaly_threshold_count || 1}
      />

      {/* <ModelInfo info={info} /> */}
    </>
  )
}
