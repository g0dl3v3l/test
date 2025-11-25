//App.jsx
import React from 'react'
import { Routes, Route, NavLink } from 'react-router-dom'
import Container from '@mui/material/Container'
import Tabs from '@mui/material/Tabs'
import Tab from '@mui/material/Tab'

import Dashboard from './pages/Dashboard'
import PodDetails from './pages/PodDetails'
import AnomalyList from './components/AnomalyList'
import AnomalyDetails from './pages/AnomalyDetails'
import TrainGraphs from './pages/TrainGraphs'
import Header from './components/Header' // <-- add

export default function App() {
  const [tab, setTab] = React.useState(0)

  return (
    <Container maxWidth="lg" sx={{ py: 4 }}>
      <Header title="Anomalyzer" /> {/* <-- logo left, title centered */}
      <Tabs value={tab} onChange={(_, v) => setTab(v)} aria-label="nav tabs">
        <Tab label="Dashboard" component={NavLink} to="/" />
        <Tab label="Train & Graphs" component={NavLink} to="/train" />
        <Tab label="Anomalies" component={NavLink} to="/anomalies" />
      </Tabs>
      <Routes>
        <Route path="/anomalies" element={<AnomalyList />} />
        <Route path="/anomalies/:podId/:timestamp" element={<AnomalyDetails />} />
        <Route path="/" element={<Dashboard />} />
        <Route path="/pod/:podId" element={<PodDetails />} />
        <Route path="/train" element={<TrainGraphs />} />
      </Routes>
    </Container>
  )
}
